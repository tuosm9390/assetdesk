import csv
import io
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.asset import AssetAssignment, AssetStatus, HardwareAsset
from app.models.ops import Notification, NotificationType
from app.models.ticket import ChecklistItemType, Ticket, TicketChecklist
from app.models.user import User, UserRole
from app.schemas.asset import (
    AssetAssignRequest,
    AssetReturnRequest,
    AssetStatusChangeRequest,
    HardwareAssetCreate,
    HardwareAssetDetailOut,
    HardwareAssetOut,
    HardwareAssetUpdate,
    LinkedTicketSummary,
    PaginatedAssetsResponse,
)
from app.services.audit_service import record_audit_log

ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    AssetStatus.IN_STOCK.value: {AssetStatus.IN_REPAIR.value, AssetStatus.RETIRED.value},
    AssetStatus.ASSIGNED.value: {AssetStatus.IN_REPAIR.value, AssetStatus.LOST.value},
    AssetStatus.IN_REPAIR.value: {AssetStatus.IN_STOCK.value, AssetStatus.RETIRED.value},
    AssetStatus.LOST.value: {AssetStatus.IN_STOCK.value, AssetStatus.RETIRED.value},
    AssetStatus.RETIRED.value: set(),
}


def _asset_snapshot(asset: HardwareAsset) -> dict[str, Any]:
    return {
        "asset_tag": asset.asset_tag,
        "status": asset.status,
        "current_user_id": asset.current_user_id,
        "location": asset.location,
        "name": asset.name,
    }


async def _load_asset_with_user(db: AsyncSession, asset_id: int) -> HardwareAsset:
    stmt = (
        select(HardwareAsset)
        .options(selectinload(HardwareAsset.current_user).selectinload(User.department))
        .where(HardwareAsset.id == asset_id)
    )
    asset = (await db.execute(stmt)).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("하드웨어 자산을 찾을 수 없습니다.", code="ASSET_NOT_FOUND")
    return asset


async def list_hardware_assets(
    db: AsyncSession,
    *,
    status: AssetStatus | None = None,
    category: str | None = None,
    keyword: str | None = None,
    user_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedAssetsResponse:
    base_stmt = select(HardwareAsset)
    if status is not None:
        base_stmt = base_stmt.where(HardwareAsset.status == status.value)
    if category:
        base_stmt = base_stmt.where(HardwareAsset.category == category)
    if user_id is not None:
        base_stmt = base_stmt.where(HardwareAsset.current_user_id == user_id)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        base_stmt = base_stmt.where(
            or_(
                HardwareAsset.asset_tag.ilike(pattern),
                HardwareAsset.serial_number.ilike(pattern),
                HardwareAsset.name.ilike(pattern),
                HardwareAsset.manufacturer.ilike(pattern),
                HardwareAsset.model_name.ilike(pattern),
            )
        )

    total = (await db.execute(select(func.count()).select_from(base_stmt.subquery()))).scalar_one()

    items_stmt = (
        base_stmt.options(selectinload(HardwareAsset.current_user).selectinload(User.department))
        .order_by(HardwareAsset.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    assets = (await db.execute(items_stmt)).scalars().all()

    counts_rows = (
        await db.execute(
            select(HardwareAsset.status, func.count(HardwareAsset.id)).group_by(
                HardwareAsset.status
            )
        )
    ).all()
    status_counts = {s.value: 0 for s in AssetStatus}
    for st, cnt in counts_rows:
        status_counts[st] = cnt

    return PaginatedAssetsResponse(
        items=[HardwareAssetOut.model_validate(a) for a in assets],
        total=total,
        page=page,
        page_size=page_size,
        status_counts=status_counts,
    )


async def list_my_hardware_assets(db: AsyncSession, user_id: int) -> list[HardwareAssetOut]:
    stmt = (
        select(HardwareAsset)
        .options(selectinload(HardwareAsset.current_user).selectinload(User.department))
        .where(HardwareAsset.current_user_id == user_id)
        .order_by(HardwareAsset.updated_at.desc())
    )
    assets = (await db.execute(stmt)).scalars().all()
    return [HardwareAssetOut.model_validate(a) for a in assets]


async def get_hardware_asset_detail(
    db: AsyncSession, asset_id: int, actor: User
) -> HardwareAssetDetailOut:
    stmt = (
        select(HardwareAsset)
        .options(
            selectinload(HardwareAsset.current_user).selectinload(User.department),
            selectinload(HardwareAsset.assignments)
            .selectinload(AssetAssignment.user)
            .selectinload(User.department),
            selectinload(HardwareAsset.assignments)
            .selectinload(AssetAssignment.assigner)
            .selectinload(User.department),
        )
        .where(HardwareAsset.id == asset_id)
    )
    asset = (await db.execute(stmt)).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("하드웨어 자산을 찾을 수 없습니다.", code="ASSET_NOT_FOUND")

    if actor.role == UserRole.EMPLOYEE.value and asset.current_user_id != actor.id:
        raise ForbiddenError("본인에게 지급된 자산만 조회할 수 있습니다.")

    tickets_stmt = (
        select(Ticket)
        .where(Ticket.hardware_asset_id == asset_id)
        .order_by(Ticket.created_at.desc())
    )
    linked_tickets = (await db.execute(tickets_stmt)).scalars().all()

    from app.schemas.asset import AssetAssignmentOut

    sorted_assignments = sorted(asset.assignments, key=lambda a: a.assigned_at, reverse=True)
    detail = HardwareAssetDetailOut.model_validate(asset)
    detail.assignments = [AssetAssignmentOut.model_validate(a) for a in sorted_assignments]
    detail.linked_tickets = [LinkedTicketSummary.model_validate(t) for t in linked_tickets]
    return detail


async def create_hardware_asset(
    db: AsyncSession, payload: HardwareAssetCreate, actor: User
) -> HardwareAssetOut:
    asset = HardwareAsset(
        asset_tag=payload.asset_tag.strip().upper(),
        serial_number=payload.serial_number.strip(),
        category=payload.category.value,
        name=payload.name.strip(),
        manufacturer=payload.manufacturer.strip(),
        model_name=payload.model_name.strip(),
        status=AssetStatus.IN_STOCK.value,
        purchased_at=payload.purchased_at,
        warranty_expires_at=payload.warranty_expires_at,
        purchase_price=payload.purchase_price,
        location=payload.location.strip(),
    )
    db.add(asset)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(
            "동일한 자산 태그 또는 시리얼 번호가 이미 등록되어 있습니다.",
            code="DUPLICATE_ASSET",
        ) from exc

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="HARDWARE_ASSET",
        target_id=asset.id,
        action="CREATE",
        before_state=None,
        after_state=_asset_snapshot(asset),
    )
    await db.commit()
    return HardwareAssetOut.model_validate(await _load_asset_with_user(db, asset.id))


async def update_hardware_asset(
    db: AsyncSession, asset_id: int, payload: HardwareAssetUpdate, actor: User
) -> HardwareAssetOut:
    asset = await _load_asset_with_user(db, asset_id)
    before = _asset_snapshot(asset)

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if field == "category" and value is not None:
            setattr(asset, field, value.value)
        elif isinstance(value, str):
            setattr(asset, field, value.strip())
        else:
            setattr(asset, field, value)

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="HARDWARE_ASSET",
        target_id=asset.id,
        action="UPDATE",
        before_state=before,
        after_state=_asset_snapshot(asset),
    )
    await db.commit()
    return HardwareAssetOut.model_validate(await _load_asset_with_user(db, asset.id))


async def assign_hardware_asset(
    db: AsyncSession, asset_id: int, payload: AssetAssignRequest, actor: User
) -> HardwareAssetOut:
    """Row-level lock(FOR UPDATE) + Partial Unique Index 이중 방어로 중복 지급을 차단합니다."""
    stmt = select(HardwareAsset).where(HardwareAsset.id == asset_id).with_for_update()
    asset = (await db.execute(stmt)).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("하드웨어 자산을 찾을 수 없습니다.", code="ASSET_NOT_FOUND")

    if asset.status != AssetStatus.IN_STOCK.value:
        raise ConflictError(
            f"현재 상태({asset.status})에서는 지급할 수 없습니다. 재고(IN_STOCK) 상태의 자산만 지급 가능합니다.",
            code="ASSET_NOT_IN_STOCK",
        )

    target_user = (
        await db.execute(select(User).where(User.id == payload.user_id))
    ).scalar_one_or_none()
    if target_user is None:
        raise NotFoundError("지급 대상 임직원을 찾을 수 없습니다.", code="USER_NOT_FOUND")

    before = _asset_snapshot(asset)
    asset.status = AssetStatus.ASSIGNED.value
    asset.current_user_id = target_user.id
    if payload.location:
        asset.location = payload.location.strip()

    assignment = AssetAssignment(
        asset_id=asset.id,
        user_id=target_user.id,
        assigned_by=actor.id,
        note=payload.note.strip(),
    )
    db.add(assignment)

    db.add(
        Notification(
            user_id=target_user.id,
            type=NotificationType.ASSET_ASSIGNED.value,
            title="하드웨어 자산이 지급되었습니다",
            message=f"{asset.asset_tag} ({asset.name}) 장비가 배정되었습니다.",
            link_url=f"/assets/{asset.id}",
        )
    )

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="HARDWARE_ASSET",
        target_id=asset.id,
        action="ASSIGN",
        before_state=before,
        after_state=_asset_snapshot(asset),
    )

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(
            "동시에 다른 요청이 해당 자산을 배정했습니다. 새로고침 후 다시 확인해 주세요.",
            code="CONCURRENT_ASSIGNMENT",
        ) from exc

    return HardwareAssetOut.model_validate(await _load_asset_with_user(db, asset.id))


async def return_hardware_asset(
    db: AsyncSession, asset_id: int, payload: AssetReturnRequest, actor: User
) -> HardwareAssetOut:
    if payload.next_status not in {AssetStatus.IN_STOCK, AssetStatus.IN_REPAIR}:
        raise BadRequestError("반납 후 상태는 IN_STOCK 또는 IN_REPAIR만 선택할 수 있습니다.")

    stmt = select(HardwareAsset).where(HardwareAsset.id == asset_id).with_for_update()
    asset = (await db.execute(stmt)).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("하드웨어 자산을 찾을 수 없습니다.", code="ASSET_NOT_FOUND")

    if asset.status != AssetStatus.ASSIGNED.value:
        raise ConflictError(
            "현재 지급(ASSIGNED) 중인 자산만 회수할 수 있습니다.",
            code="ASSET_NOT_ASSIGNED",
        )

    before = _asset_snapshot(asset)
    now = datetime.now(UTC)

    active_assignment = (
        await db.execute(
            select(AssetAssignment).where(
                AssetAssignment.asset_id == asset.id,
                AssetAssignment.returned_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if active_assignment is not None:
        active_assignment.returned_at = now
        active_assignment.return_condition = payload.return_condition.value
        if payload.note.strip():
            active_assignment.note = (
                f"{active_assignment.note} / 반납: {payload.note.strip()}".strip(" /")
            )

    asset.status = payload.next_status.value
    asset.current_user_id = None
    asset.location = payload.location.strip()

    # 연결된 미완료 오프보딩 하드웨어 회수 체크리스트 자동 완료 처리
    checklist_items = (
        (
            await db.execute(
                select(TicketChecklist).where(
                    TicketChecklist.item_type == ChecklistItemType.HARDWARE_RETURN.value,
                    TicketChecklist.ref_id == asset.id,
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
        target_type="HARDWARE_ASSET",
        target_id=asset.id,
        action="RETURN",
        before_state=before,
        after_state=_asset_snapshot(asset),
    )
    await db.commit()
    return HardwareAssetOut.model_validate(await _load_asset_with_user(db, asset.id))


async def change_hardware_asset_status(
    db: AsyncSession, asset_id: int, payload: AssetStatusChangeRequest, actor: User
) -> HardwareAssetOut:
    if payload.status == AssetStatus.RETIRED and actor.role != UserRole.ADMIN.value:
        raise ForbiddenError("자산 폐기(RETIRED) 처리는 관리자(ADMIN)만 수행할 수 있습니다.")

    stmt = select(HardwareAsset).where(HardwareAsset.id == asset_id).with_for_update()
    asset = (await db.execute(stmt)).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("하드웨어 자산을 찾을 수 없습니다.", code="ASSET_NOT_FOUND")

    allowed = ALLOWED_STATUS_TRANSITIONS.get(asset.status, set())
    if payload.status.value not in allowed:
        raise ConflictError(
            f"자산 상태를 {asset.status}에서 {payload.status.value}(으)로 직접 변경할 수 없습니다.",
            code="INVALID_STATUS_TRANSITION",
        )

    before = _asset_snapshot(asset)
    now = datetime.now(UTC)

    # ASSIGNED에서 IN_REPAIR 또는 LOST로 전이 시 기존 활성 배정 종료
    if asset.status == AssetStatus.ASSIGNED.value:
        active_assignment = (
            await db.execute(
                select(AssetAssignment).where(
                    AssetAssignment.asset_id == asset.id,
                    AssetAssignment.returned_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if active_assignment is not None:
            active_assignment.returned_at = now
            active_assignment.return_condition = (
                "LOST" if payload.status == AssetStatus.LOST else "DAMAGED"
            )
        asset.current_user_id = None

    asset.status = payload.status.value
    if payload.location:
        asset.location = payload.location.strip()

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="HARDWARE_ASSET",
        target_id=asset.id,
        action="STATUS_CHANGE",
        before_state=before,
        after_state=_asset_snapshot(asset),
    )
    await db.commit()
    return HardwareAssetOut.model_validate(await _load_asset_with_user(db, asset.id))


async def export_hardware_assets_csv(
    db: AsyncSession,
    *,
    status: AssetStatus | None = None,
    category: str | None = None,
    keyword: str | None = None,
) -> str:
    result = await list_hardware_assets(
        db, status=status, category=category, keyword=keyword, page=1, page_size=5000
    )
    buffer = io.StringIO()
    buffer.write("\ufeff")  # UTF-8 BOM for Excel Korean compatibility
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "자산 태그",
            "카테고리",
            "장비명",
            "제조사",
            "모델명",
            "시리얼 번호",
            "상태",
            "현재 사용자",
            "부서",
            "구매일",
            "보증 만료일",
            "구매가(원)",
            "위치",
        ]
    )
    for asset in result.items:
        writer.writerow(
            [
                asset.asset_tag,
                asset.category,
                asset.name,
                asset.manufacturer,
                asset.model_name,
                asset.serial_number,
                asset.status,
                asset.current_user.name if asset.current_user else "",
                asset.current_user.department.name
                if asset.current_user and asset.current_user.department
                else "",
                asset.purchased_at.isoformat() if asset.purchased_at else "",
                asset.warranty_expires_at.isoformat() if asset.warranty_expires_at else "",
                asset.purchase_price,
                asset.location,
            ]
        )
    return buffer.getvalue()
