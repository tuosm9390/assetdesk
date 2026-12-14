import csv
import io
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ConflictError, NotFoundError
from app.models.license import (
    BillingCycle,
    LicenseAssignment,
    LicenseStatus,
    LicenseType,
    SoftwareLicense,
)
from app.models.ops import Notification, NotificationType
from app.models.ticket import ChecklistItemType, TicketChecklist
from app.models.user import User
from app.schemas.license import (
    LicenseAssignmentOut,
    LicenseAssignRequest,
    LicenseListSummary,
    LicenseRevokeRequest,
    MyLicenseOut,
    SoftwareLicenseCreate,
    SoftwareLicenseDetailOut,
    SoftwareLicenseOut,
    SoftwareLicenseUpdate,
)
from app.services.audit_service import record_audit_log


def _compute_status(current_status: str, renewal_date: date | None) -> str:
    if current_status == LicenseStatus.CANCELLED.value:
        return current_status
    if renewal_date is None:
        return LicenseStatus.ACTIVE.value
    days = (renewal_date - date.today()).days
    if days < 0:
        return LicenseStatus.EXPIRED.value
    if days <= 30:
        return LicenseStatus.EXPIRING.value
    return LicenseStatus.ACTIVE.value


def _to_license_out(lic: SoftwareLicense, used_seats: int) -> SoftwareLicenseOut:
    available_seats = max(lic.total_seats - used_seats, 0)
    days_until_renewal = (lic.renewal_date - date.today()).days if lic.renewal_date else None

    if lic.license_type == LicenseType.SITE_WIDE.value:
        base_cost = lic.cost_per_seat
    else:
        base_cost = lic.cost_per_seat * lic.total_seats

    monthly_cost = (
        round(base_cost / 12) if lic.billing_cycle == BillingCycle.ANNUAL.value else base_cost
    )
    computed_status = _compute_status(lic.status, lic.renewal_date)

    return SoftwareLicenseOut(
        id=lic.id,
        name=lic.name,
        vendor=lic.vendor,
        plan_name=lic.plan_name,
        license_type=lic.license_type,
        total_seats=lic.total_seats,
        used_seats=used_seats,
        available_seats=available_seats,
        cost_per_seat=lic.cost_per_seat,
        billing_cycle=lic.billing_cycle,
        monthly_cost_estimate=monthly_cost,
        renewal_date=lic.renewal_date,
        days_until_renewal=days_until_renewal,
        status=computed_status,
        notes=lic.notes,
        created_at=lic.created_at,
        updated_at=lic.updated_at,
    )


def _license_snapshot(lic: SoftwareLicense) -> dict[str, Any]:
    return {
        "name": lic.name,
        "total_seats": lic.total_seats,
        "cost_per_seat": lic.cost_per_seat,
        "status": lic.status,
        "renewal_date": lic.renewal_date.isoformat() if lic.renewal_date else None,
    }


async def _active_seat_count(db: AsyncSession, license_id: int) -> int:
    return (
        await db.execute(
            select(func.count(LicenseAssignment.id)).where(
                LicenseAssignment.license_id == license_id,
                LicenseAssignment.revoked_at.is_(None),
            )
        )
    ).scalar_one()


async def list_software_licenses(
    db: AsyncSession,
    *,
    status: LicenseStatus | None = None,
    keyword: str | None = None,
) -> LicenseListSummary:
    stmt = select(SoftwareLicense).order_by(SoftwareLicense.renewal_date.asc().nulls_last())
    if keyword:
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                SoftwareLicense.name.ilike(pattern),
                SoftwareLicense.vendor.ilike(pattern),
                SoftwareLicense.plan_name.ilike(pattern),
            )
        )
    licenses = (await db.execute(stmt)).scalars().all()

    counts_rows = (
        await db.execute(
            select(LicenseAssignment.license_id, func.count(LicenseAssignment.id))
            .where(LicenseAssignment.revoked_at.is_(None))
            .group_by(LicenseAssignment.license_id)
        )
    ).all()
    used_map = dict(counts_rows)

    all_items = [_to_license_out(lic, used_map.get(lic.id, 0)) for lic in licenses]
    if status is not None:
        filtered = [item for item in all_items if item.status == status.value]
    else:
        filtered = all_items

    return LicenseListSummary(
        items=filtered,
        total_licenses=len(filtered),
        total_seats=sum(i.total_seats for i in filtered),
        used_seats=sum(i.used_seats for i in filtered),
        expiring_soon_count=sum(
            1
            for i in filtered
            if i.days_until_renewal is not None and 0 <= i.days_until_renewal <= 30
        ),
        monthly_total_cost=sum(i.monthly_cost_estimate for i in filtered),
    )


async def list_my_licenses(db: AsyncSession, user_id: int) -> list[MyLicenseOut]:
    stmt = (
        select(LicenseAssignment)
        .options(selectinload(LicenseAssignment.license))
        .where(
            LicenseAssignment.user_id == user_id,
            LicenseAssignment.revoked_at.is_(None),
        )
        .order_by(LicenseAssignment.assigned_at.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [
        MyLicenseOut(
            assignment_id=row.id,
            license_id=row.license_id,
            name=row.license.name,
            vendor=row.license.vendor,
            plan_name=row.license.plan_name,
            assigned_at=row.assigned_at,
            renewal_date=row.license.renewal_date,
            note=row.note,
        )
        for row in rows
    ]


async def get_software_license_detail(
    db: AsyncSession, license_id: int
) -> SoftwareLicenseDetailOut:
    stmt = (
        select(SoftwareLicense)
        .options(
            selectinload(SoftwareLicense.assignments)
            .selectinload(LicenseAssignment.user)
            .selectinload(User.department),
            selectinload(SoftwareLicense.assignments)
            .selectinload(LicenseAssignment.assigner)
            .selectinload(User.department),
        )
        .where(SoftwareLicense.id == license_id)
    )
    lic = (await db.execute(stmt)).scalar_one_or_none()
    if lic is None:
        raise NotFoundError("소프트웨어 라이선스를 찾을 수 없습니다.", code="LICENSE_NOT_FOUND")

    used = sum(1 for a in lic.assignments if a.revoked_at is None)
    base = _to_license_out(lic, used)
    sorted_assignments = sorted(
        lic.assignments,
        key=lambda a: (a.revoked_at is not None, -a.assigned_at.timestamp()),
    )
    return SoftwareLicenseDetailOut(
        **base.model_dump(),
        assignments=[LicenseAssignmentOut.model_validate(a) for a in sorted_assignments],
    )


async def create_software_license(
    db: AsyncSession, payload: SoftwareLicenseCreate, actor: User
) -> SoftwareLicenseOut:
    status = _compute_status(LicenseStatus.ACTIVE.value, payload.renewal_date)
    lic = SoftwareLicense(
        name=payload.name.strip(),
        vendor=payload.vendor.strip(),
        plan_name=payload.plan_name.strip(),
        license_type=payload.license_type.value,
        total_seats=payload.total_seats,
        cost_per_seat=payload.cost_per_seat,
        billing_cycle=payload.billing_cycle.value,
        renewal_date=payload.renewal_date,
        status=status,
        notes=payload.notes.strip(),
    )
    db.add(lic)
    await db.flush()

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="SOFTWARE_LICENSE",
        target_id=lic.id,
        action="CREATE",
        before_state=None,
        after_state=_license_snapshot(lic),
    )
    await db.commit()
    await db.refresh(lic)
    return _to_license_out(lic, 0)


async def update_software_license(
    db: AsyncSession, license_id: int, payload: SoftwareLicenseUpdate, actor: User
) -> SoftwareLicenseOut:
    stmt = select(SoftwareLicense).where(SoftwareLicense.id == license_id).with_for_update()
    lic = (await db.execute(stmt)).scalar_one_or_none()
    if lic is None:
        raise NotFoundError("소프트웨어 라이선스를 찾을 수 없습니다.", code="LICENSE_NOT_FOUND")

    used = await _active_seat_count(db, lic.id)
    if payload.total_seats is not None and payload.total_seats < used:
        raise ConflictError(
            f"현재 사용 중인 시트({used}석)보다 총 시트 수({payload.total_seats}석)를 적게 줄일 수 없습니다.",
            code="SEATS_BELOW_USED",
        )

    before = _license_snapshot(lic)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if hasattr(value, "value"):
            setattr(lic, field, value.value)
        elif isinstance(value, str):
            setattr(lic, field, value.strip())
        else:
            setattr(lic, field, value)

    if "status" not in updates:
        lic.status = _compute_status(lic.status, lic.renewal_date)

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="SOFTWARE_LICENSE",
        target_id=lic.id,
        action="UPDATE",
        before_state=before,
        after_state=_license_snapshot(lic),
    )
    await db.commit()
    await db.refresh(lic)
    return _to_license_out(lic, used)


async def assign_license_seat(
    db: AsyncSession, license_id: int, payload: LicenseAssignRequest, actor: User
) -> SoftwareLicenseDetailOut:
    """Row-level lock(FOR UPDATE)으로 시트 초과 발급 및 동일 사용자 중복 할당을 차단합니다."""
    stmt = select(SoftwareLicense).where(SoftwareLicense.id == license_id).with_for_update()
    lic = (await db.execute(stmt)).scalar_one_or_none()
    if lic is None:
        raise NotFoundError("소프트웨어 라이선스를 찾을 수 없습니다.", code="LICENSE_NOT_FOUND")

    if lic.status == LicenseStatus.CANCELLED.value:
        raise ConflictError(
            "해지된 라이선스에는 시트를 할당할 수 없습니다.", code="LICENSE_CANCELLED"
        )

    target_user = (
        await db.execute(select(User).where(User.id == payload.user_id))
    ).scalar_one_or_none()
    if target_user is None:
        raise NotFoundError("할당 대상 임직원을 찾을 수 없습니다.", code="USER_NOT_FOUND")

    existing = (
        await db.execute(
            select(LicenseAssignment).where(
                LicenseAssignment.license_id == lic.id,
                LicenseAssignment.user_id == target_user.id,
                LicenseAssignment.revoked_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(
            "해당 임직원은 이미 이 라이선스 시트를 보유하고 있습니다.",
            code="ALREADY_ASSIGNED",
        )

    used = await _active_seat_count(db, lic.id)
    if lic.license_type == LicenseType.SEAT_BASED.value and used >= lic.total_seats:
        raise ConflictError(
            f"잔여 시트가 부족합니다. ({used}/{lic.total_seats} 사용 중)",
            code="NO_AVAILABLE_SEATS",
        )

    db.add(
        LicenseAssignment(
            license_id=lic.id,
            user_id=target_user.id,
            assigned_by=actor.id,
            note=payload.note.strip(),
        )
    )
    db.add(
        Notification(
            user_id=target_user.id,
            type=NotificationType.ASSET_ASSIGNED.value,
            title="SaaS 라이선스가 할당되었습니다",
            message=f"{lic.name} ({lic.plan_name}) 시트가 부여되었습니다.",
            link_url="/assets",
        )
    )

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="SOFTWARE_LICENSE",
        target_id=lic.id,
        action="ASSIGN",
        before_state={"used_seats": used},
        after_state={"used_seats": used + 1, "assigned_user_id": target_user.id},
    )

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(
            "동시 시트 할당 충돌이 발생했습니다.", code="CONCURRENT_LICENSE_ASSIGN"
        ) from exc

    return await get_software_license_detail(db, lic.id)


async def revoke_license_seat(
    db: AsyncSession, license_id: int, payload: LicenseRevokeRequest, actor: User
) -> SoftwareLicenseDetailOut:
    stmt = select(SoftwareLicense).where(SoftwareLicense.id == license_id).with_for_update()
    lic = (await db.execute(stmt)).scalar_one_or_none()
    if lic is None:
        raise NotFoundError("소프트웨어 라이선스를 찾을 수 없습니다.", code="LICENSE_NOT_FOUND")

    assignment = (
        await db.execute(
            select(LicenseAssignment).where(
                LicenseAssignment.license_id == lic.id,
                LicenseAssignment.user_id == payload.user_id,
                LicenseAssignment.revoked_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if assignment is None:
        raise NotFoundError(
            "해당 임직원의 활성 라이선스 시트를 찾을 수 없습니다.", code="ASSIGNMENT_NOT_FOUND"
        )

    used = await _active_seat_count(db, lic.id)
    now = datetime.now(UTC)
    assignment.revoked_at = now
    if payload.note.strip():
        assignment.note = f"{assignment.note} / 회수: {payload.note.strip()}".strip(" /")

    # 연결된 미완료 오프보딩 라이선스 회수 체크리스트 자동 완료 처리 (대상 임직원 일치 검증)
    from app.models.ticket import Ticket

    checklist_items = (
        (
            await db.execute(
                select(TicketChecklist)
                .join(Ticket, Ticket.id == TicketChecklist.ticket_id)
                .where(
                    Ticket.target_user_id == payload.user_id,
                    TicketChecklist.item_type == ChecklistItemType.LICENSE_REVOKE.value,
                    TicketChecklist.ref_id == lic.id,
                    TicketChecklist.is_completed.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    for item in checklist_items:
        item.is_completed = True
        item.completed_by = actor.id
        item.completed_at = now

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="SOFTWARE_LICENSE",
        target_id=lic.id,
        action="REVOKE",
        before_state={"used_seats": used, "user_id": payload.user_id},
        after_state={"used_seats": max(used - 1, 0), "revoked_user_id": payload.user_id},
    )
    await db.commit()
    return await get_software_license_detail(db, lic.id)


async def export_licenses_csv(
    db: AsyncSession, *, status: LicenseStatus | None = None, keyword: str | None = None
) -> str:
    summary = await list_software_licenses(db, status=status, keyword=keyword)
    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "라이선스명",
            "벤더",
            "플랜",
            "유형",
            "총 시트",
            "사용 중",
            "잔여 시트",
            "결제 주기",
            "시트당 단가(원)",
            "월 추정 비용(원)",
            "갱신일",
            "상태",
        ]
    )
    for lic in summary.items:
        writer.writerow(
            [
                lic.name,
                lic.vendor,
                lic.plan_name,
                lic.license_type,
                lic.total_seats,
                lic.used_seats,
                lic.available_seats,
                lic.billing_cycle,
                lic.cost_per_seat,
                lic.monthly_cost_estimate,
                lic.renewal_date.isoformat() if lic.renewal_date else "",
                lic.status,
            ]
        )
    return buffer.getvalue()
