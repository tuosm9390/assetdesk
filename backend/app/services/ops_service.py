from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    AssetStatus,
    AuditLog,
    BillingCycle,
    HardwareAsset,
    LicenseAssignment,
    LicenseStatus,
    LicenseType,
    SoftwareLicense,
    Ticket,
    TicketCategory,
    TicketPriority,
    TicketStatus,
    User,
)
from app.schemas.ops import (
    AuditLogOut,
    ChartBucket,
    DashboardSummaryResponse,
    ExpiringAssetAlert,
    ExpiringLicenseAlert,
    PaginatedAuditLogsResponse,
)

STATUS_LABELS_KO = {
    TicketStatus.OPEN.value: "접수됨",
    TicketStatus.IN_PROGRESS.value: "처리 중",
    TicketStatus.WAITING_FOR_USER.value: "사용자 대기",
    TicketStatus.RESOLVED.value: "해결 완료",
    TicketStatus.CLOSED.value: "종료",
    TicketStatus.CANCELLED.value: "취소됨",
}

CATEGORY_LABELS_KO = {
    TicketCategory.HARDWARE.value: "하드웨어",
    TicketCategory.SOFTWARE.value: "소프트웨어",
    TicketCategory.NETWORK.value: "네트워크",
    TicketCategory.ACCOUNT.value: "계정·권한",
    TicketCategory.SECURITY.value: "보안",
}

ASSET_STATUS_LABELS_KO = {
    AssetStatus.IN_STOCK.value: "재고",
    AssetStatus.ASSIGNED.value: "지급됨",
    AssetStatus.IN_REPAIR.value: "수리중",
    AssetStatus.LOST.value: "분실",
    AssetStatus.RETIRED.value: "폐기",
}


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


async def get_dashboard_summary(db: AsyncSession) -> DashboardSummaryResponse:
    now = datetime.now(UTC)
    today = date.today()
    in_30_days = today + timedelta(days=30)

    tickets = (await db.execute(select(Ticket))).scalars().all()
    closed_set = {TicketStatus.CLOSED.value, TicketStatus.CANCELLED.value}

    open_tickets = sum(1 for t in tickets if t.status not in closed_set)
    urgent_open = sum(
        1
        for t in tickets
        if t.status not in closed_set
        and t.priority in {TicketPriority.P1.value, TicketPriority.P2.value}
    )

    # SLA 준수율: 마감 시각이 설정된 티켓 중 기한 내 해결 또는 현재 정상/일시정지 비율
    sla_candidates = [
        t
        for t in tickets
        if t.sla_resolution_due_at is not None and t.status != TicketStatus.CANCELLED.value
    ]
    sla_met = 0
    for t in sla_candidates:
        due = _ensure_utc(t.sla_resolution_due_at)  # type: ignore[arg-type]
        if t.resolved_at is not None:
            if _ensure_utc(t.resolved_at) <= due:
                sla_met += 1
        elif t.sla_paused_at is not None or now <= due:
            sla_met += 1
    sla_compliance_rate = (
        round((sla_met / len(sla_candidates)) * 100, 1) if sla_candidates else 100.0
    )

    # 평균 해결 시간 (MTTR, 분)
    mttr_values = [
        (_ensure_utc(t.resolved_at) - _ensure_utc(t.created_at)).total_seconds() / 60
        for t in tickets
        if t.resolved_at is not None
    ]
    avg_mttr = round(sum(mttr_values) / len(mttr_values), 1) if mttr_values else None

    # 평균 CSAT 만족도
    csat_values = [t.csat_score for t in tickets if t.csat_score is not None]
    avg_csat = round(sum(csat_values) / len(csat_values), 2) if csat_values else None

    status_map = {s.value: 0 for s in TicketStatus}
    cat_map = {c.value: 0 for c in TicketCategory}
    for t in tickets:
        status_map[t.status] = status_map.get(t.status, 0) + 1
        cat_map[t.category] = cat_map.get(t.category, 0) + 1

    # 하드웨어 자산 현황 & 가동률
    assets = (await db.execute(select(HardwareAsset))).scalars().all()
    asset_map = {s.value: 0 for s in AssetStatus}
    for a in assets:
        asset_map[a.status] = asset_map.get(a.status, 0) + 1

    active_pool = len(assets) - asset_map.get(AssetStatus.RETIRED.value, 0)
    asset_utilization_rate = (
        round((asset_map.get(AssetStatus.ASSIGNED.value, 0) / active_pool) * 100, 1)
        if active_pool > 0
        else 0.0
    )

    expiring_warranties = [
        ExpiringAssetAlert(
            id=a.id,
            asset_tag=a.asset_tag,
            name=a.name,
            warranty_expires_at=a.warranty_expires_at,
            days_left=(a.warranty_expires_at - today).days,
        )
        for a in assets
        if a.warranty_expires_at is not None
        and a.status != AssetStatus.RETIRED.value
        and today <= a.warranty_expires_at <= in_30_days
    ]
    expiring_warranties.sort(key=lambda x: x.days_left)

    # SaaS 라이선스 비용 & 만료 임박
    licenses = (await db.execute(select(SoftwareLicense))).scalars().all()
    used_rows = (
        await db.execute(
            select(LicenseAssignment.license_id, func.count(LicenseAssignment.id))
            .where(LicenseAssignment.revoked_at.is_(None))
            .group_by(LicenseAssignment.license_id)
        )
    ).all()
    used_map = dict(used_rows)

    monthly_saas_cost = 0
    expiring_licenses: list[ExpiringLicenseAlert] = []
    for lic in licenses:
        if lic.status == LicenseStatus.CANCELLED.value:
            continue
        base_cost = (
            lic.cost_per_seat
            if lic.license_type == LicenseType.SITE_WIDE.value
            else lic.cost_per_seat * lic.total_seats
        )
        monthly_saas_cost += (
            round(base_cost / 12) if lic.billing_cycle == BillingCycle.ANNUAL.value else base_cost
        )
        if lic.renewal_date is not None and today <= lic.renewal_date <= in_30_days:
            expiring_licenses.append(
                ExpiringLicenseAlert(
                    id=lic.id,
                    name=lic.name,
                    vendor=lic.vendor,
                    renewal_date=lic.renewal_date,
                    days_left=(lic.renewal_date - today).days,
                    used_seats=used_map.get(lic.id, 0),
                    total_seats=lic.total_seats,
                )
            )
    expiring_licenses.sort(key=lambda x: x.days_left)

    return DashboardSummaryResponse(
        open_tickets=open_tickets,
        urgent_open_tickets=urgent_open,
        sla_compliance_rate=sla_compliance_rate,
        avg_mttr_minutes=avg_mttr,
        avg_csat_score=avg_csat,
        asset_utilization_rate=asset_utilization_rate,
        monthly_saas_cost=monthly_saas_cost,
        tickets_by_status=[
            ChartBucket(key=k, name=STATUS_LABELS_KO.get(k, k), value=v)
            for k, v in status_map.items()
        ],
        tickets_by_category=[
            ChartBucket(key=k, name=CATEGORY_LABELS_KO.get(k, k), value=v)
            for k, v in cat_map.items()
        ],
        assets_by_status=[
            ChartBucket(key=k, name=ASSET_STATUS_LABELS_KO.get(k, k), value=v)
            for k, v in asset_map.items()
        ],
        expiring_warranties=expiring_warranties,
        expiring_licenses=expiring_licenses,
    )


async def list_audit_logs(
    db: AsyncSession,
    *,
    target_type: str | None = None,
    action: str | None = None,
    page: int = 1,
    page_size: int = 30,
) -> PaginatedAuditLogsResponse:
    base = select(AuditLog)
    if target_type:
        base = base.where(AuditLog.target_type == target_type)
    if action:
        base = base.where(AuditLog.action == action)

    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
    items = (
        (
            await db.execute(
                base.options(selectinload(AuditLog.actor).selectinload(User.department))
                .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )

    return PaginatedAuditLogsResponse(
        items=[AuditLogOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )
