import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.asset import HardwareAsset
from app.models.license import LicenseAssignment, SoftwareLicense
from app.models.ops import Notification, NotificationType
from app.models.sla import Holiday, SlaPolicy, TicketPriority
from app.models.ticket import (
    Attachment,
    ChecklistItemType,
    Ticket,
    TicketChecklist,
    TicketComment,
    TicketStatus,
    TicketType,
)
from app.models.user import User, UserRole
from app.schemas.ticket import (
    AttachmentOut,
    PaginatedTicketsResponse,
    TicketAssignRequest,
    TicketChecklistAddRequest,
    TicketChecklistOut,
    TicketChecklistToggleRequest,
    TicketCommentCreate,
    TicketCommentOut,
    TicketCreate,
    TicketCsatRequest,
    TicketDetailOut,
    TicketOut,
    TicketPriorityChangeRequest,
    TicketStatusChangeRequest,
)
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_and_push_notification, send_slack_webhook
from app.services.sla_engine import (
    add_sla_minutes,
    calculate_elapsed_sla_minutes,
    compute_sla_status,
)
from app.storage.base import StorageProvider

MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024  # 5 MB

ALLOWED_TICKET_TRANSITIONS: dict[str, set[str]] = {
    TicketStatus.OPEN.value: {TicketStatus.IN_PROGRESS.value, TicketStatus.CANCELLED.value},
    TicketStatus.IN_PROGRESS.value: {
        TicketStatus.WAITING_FOR_USER.value,
        TicketStatus.RESOLVED.value,
        TicketStatus.OPEN.value,
    },
    TicketStatus.WAITING_FOR_USER.value: {
        TicketStatus.IN_PROGRESS.value,
        TicketStatus.RESOLVED.value,
    },
    TicketStatus.RESOLVED.value: {TicketStatus.CLOSED.value, TicketStatus.IN_PROGRESS.value},
    TicketStatus.CLOSED.value: set(),
    TicketStatus.CANCELLED.value: set(),
}

EMPLOYEE_ALLOWED_TRANSITIONS: set[tuple[str, str]] = {
    (TicketStatus.OPEN.value, TicketStatus.CANCELLED.value),
    (TicketStatus.WAITING_FOR_USER.value, TicketStatus.IN_PROGRESS.value),
    (TicketStatus.RESOLVED.value, TicketStatus.CLOSED.value),
    (TicketStatus.RESOLVED.value, TicketStatus.IN_PROGRESS.value),
}


def _ticket_snapshot(ticket: Ticket) -> dict[str, Any]:
    return {
        "ticket_number": ticket.ticket_number,
        "status": ticket.status,
        "priority": ticket.priority,
        "assignee_id": ticket.assignee_id,
        "sla_paused_total_minutes": ticket.sla_paused_total_minutes,
    }


async def _get_holiday_set(db: AsyncSession) -> set[date]:
    rows = (await db.execute(select(Holiday.holiday_date))).scalars().all()
    return set(rows)


async def _get_sla_policy(db: AsyncSession, priority: str) -> SlaPolicy | None:
    return (
        await db.execute(select(SlaPolicy).where(SlaPolicy.priority == priority))
    ).scalar_one_or_none()


def _to_ticket_out(ticket: Ticket, *, checklists: list[TicketChecklist] | None = None) -> TicketOut:
    sla_status, remaining = compute_sla_status(
        ticket_status=ticket.status,
        sla_resolution_due_at=ticket.sla_resolution_due_at,
        sla_paused_at=ticket.sla_paused_at,
    )
    items = checklists if checklists is not None else ticket.checklists
    out = TicketOut.model_validate(ticket)
    out.sla_status = sla_status
    out.sla_remaining_minutes = remaining
    out.checklist_total = len(items)
    out.checklist_completed = sum(1 for item in items if item.is_completed)
    return out


async def _load_ticket_detail_entity(db: AsyncSession, ticket_id: int) -> Ticket:
    stmt = (
        select(Ticket)
        .options(
            selectinload(Ticket.requester).selectinload(User.department),
            selectinload(Ticket.assignee).selectinload(User.department),
            selectinload(Ticket.target_user).selectinload(User.department),
            selectinload(Ticket.hardware_asset),
            selectinload(Ticket.software_license),
            selectinload(Ticket.sla_policy),
            selectinload(Ticket.checklists),
            selectinload(Ticket.comments)
            .selectinload(TicketComment.author)
            .selectinload(User.department),
            selectinload(Ticket.attachments),
        )
        .where(Ticket.id == ticket_id)
        .execution_options(populate_existing=True)
    )
    ticket = (await db.execute(stmt)).scalar_one_or_none()
    if ticket is None:
        raise NotFoundError("티켓을 찾을 수 없습니다.", code="TICKET_NOT_FOUND")
    return ticket


def _assert_ticket_access(ticket: Ticket, actor: User) -> None:
    if actor.role == UserRole.EMPLOYEE.value and ticket.requester_id != actor.id:
        raise ForbiddenError("본인이 등록한 티켓만 조회하거나 수정할 수 있습니다.")


def _build_detail_out(ticket: Ticket, actor: User) -> TicketDetailOut:
    base = _to_ticket_out(ticket)
    visible_comments = [
        TicketCommentOut.model_validate(c)
        for c in ticket.comments
        if not (actor.role == UserRole.EMPLOYEE.value and c.is_internal)
    ]
    return TicketDetailOut(
        **base.model_dump(),
        checklists=[TicketChecklistOut.model_validate(i) for i in ticket.checklists],
        comments=visible_comments,
        attachments=[AttachmentOut.model_validate(a) for a in ticket.attachments],
    )


async def _generate_ticket_number(db: AsyncSession, now: datetime) -> str:
    prefix = f"TKT-{now.year}-"
    existing_count = (
        await db.execute(
            select(func.count(Ticket.id)).where(Ticket.ticket_number.like(f"{prefix}%"))
        )
    ).scalar_one()
    seq = existing_count + 1
    while True:
        candidate = f"{prefix}{seq:04d}"
        exists = (
            await db.execute(select(Ticket.id).where(Ticket.ticket_number == candidate))
        ).scalar_one_or_none()
        if exists is None:
            return candidate
        seq += 1


async def _auto_generate_checklists(db: AsyncSession, ticket: Ticket) -> None:
    """입사(ONBOARDING) 및 퇴사(OFFBOARDING) 티켓 생성 시 실무 체크리스트를 자동 생성합니다."""
    if ticket.type == TicketType.ONBOARDING.value:
        dept_code = ""
        if ticket.target_user_id:
            target = (
                await db.execute(
                    select(User)
                    .options(selectinload(User.department))
                    .where(User.id == ticket.target_user_id)
                )
            ).scalar_one_or_none()
            if target and target.department:
                dept_code = target.department.code

        if dept_code == "DEV":
            saas_title = "[라이선스 할당] GitHub Enterprise / JetBrains / Notion 시트 부여"
        elif dept_code == "DESIGN":
            saas_title = "[라이선스 할당] Figma Organization / Notion 시트 부여"
        else:
            saas_title = "[라이선스 할당] 직무별 필수 SaaS 라이선스 시트 부여"

        items = [
            ("[계정 생성] Google Workspace / Slack 사내 계정 발급", ChecklistItemType.MANUAL, None),
            (
                "[장비 지급] 표준 노트북 및 모니터 재고 배정",
                ChecklistItemType.HARDWARE_ASSIGN,
                None,
            ),
            (saas_title, ChecklistItemType.LICENSE_ASSIGN, None),
            ("[보안 설정] 사내 VPN 및 Wi-Fi 인증서 안내", ChecklistItemType.MANUAL, None),
        ]
        for idx, (title, item_type, ref_id) in enumerate(items, start=1):
            db.add(
                TicketChecklist(
                    ticket_id=ticket.id,
                    title=title,
                    item_type=item_type.value,
                    ref_id=ref_id,
                    sort_order=idx,
                )
            )

    elif ticket.type == TicketType.OFFBOARDING.value:
        sort_order = 1
        if ticket.target_user_id:
            # 1) 퇴사 대상자가 현재 보유 중인 모든 하드웨어 자산 자동 조회
            assets = (
                (
                    await db.execute(
                        select(HardwareAsset).where(
                            HardwareAsset.current_user_id == ticket.target_user_id
                        )
                    )
                )
                .scalars()
                .all()
            )
            for asset in assets:
                db.add(
                    TicketChecklist(
                        ticket_id=ticket.id,
                        title=f"[하드웨어 회수] {asset.asset_tag} {asset.name}",
                        item_type=ChecklistItemType.HARDWARE_RETURN.value,
                        ref_id=asset.id,
                        sort_order=sort_order,
                    )
                )
                sort_order += 1

            # 2) 퇴사 대상자에게 할당된 모든 활성 SaaS 라이선스 자동 조회
            lic_assignments = (
                (
                    await db.execute(
                        select(LicenseAssignment)
                        .options(selectinload(LicenseAssignment.license))
                        .where(
                            LicenseAssignment.user_id == ticket.target_user_id,
                            LicenseAssignment.revoked_at.is_(None),
                        )
                    )
                )
                .scalars()
                .all()
            )
            for assign in lic_assignments:
                db.add(
                    TicketChecklist(
                        ticket_id=ticket.id,
                        title=f"[라이선스 회수] {assign.license.name} 시트 회수",
                        item_type=ChecklistItemType.LICENSE_REVOKE.value,
                        ref_id=assign.license_id,
                        sort_order=sort_order,
                    )
                )
                sort_order += 1

        # 3) 사내 계정 비활성화 필수 항목
        db.add(
            TicketChecklist(
                ticket_id=ticket.id,
                title="[계정 비활성화] Google Workspace / Slack / VPN 접근 차단",
                item_type=ChecklistItemType.MANUAL.value,
                ref_id=None,
                sort_order=sort_order,
            )
        )


async def list_tickets(
    db: AsyncSession,
    actor: User,
    *,
    status: TicketStatus | None = None,
    priority: TicketPriority | None = None,
    ticket_type: TicketType | None = None,
    assignee_id: int | None = None,
    unassigned_only: bool = False,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> PaginatedTicketsResponse:
    scoped_base = select(Ticket)
    if actor.role == UserRole.EMPLOYEE.value:
        scoped_base = scoped_base.where(Ticket.requester_id == actor.id)

    # Status counts reflect the actor's scope before status filter
    counts_stmt = select(Ticket.status, func.count(Ticket.id)).group_by(Ticket.status)
    if actor.role == UserRole.EMPLOYEE.value:
        counts_stmt = counts_stmt.where(Ticket.requester_id == actor.id)
    counts_rows = (await db.execute(counts_stmt)).all()
    status_counts = {s.value: 0 for s in TicketStatus}
    for st, cnt in counts_rows:
        status_counts[st] = cnt

    filtered = scoped_base
    if status is not None:
        filtered = filtered.where(Ticket.status == status.value)
    if priority is not None:
        filtered = filtered.where(Ticket.priority == priority.value)
    if ticket_type is not None:
        filtered = filtered.where(Ticket.type == ticket_type.value)
    if unassigned_only:
        filtered = filtered.where(Ticket.assignee_id.is_(None))
    elif assignee_id is not None:
        filtered = filtered.where(Ticket.assignee_id == assignee_id)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        filtered = filtered.where(
            or_(
                Ticket.ticket_number.ilike(pattern),
                Ticket.title.ilike(pattern),
                Ticket.description.ilike(pattern),
            )
        )

    total = (await db.execute(select(func.count()).select_from(filtered.subquery()))).scalar_one()

    items_stmt = (
        filtered.options(
            selectinload(Ticket.requester).selectinload(User.department),
            selectinload(Ticket.assignee).selectinload(User.department),
            selectinload(Ticket.target_user).selectinload(User.department),
            selectinload(Ticket.hardware_asset),
            selectinload(Ticket.software_license),
            selectinload(Ticket.checklists),
        )
        .order_by(Ticket.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    tickets = (await db.execute(items_stmt)).scalars().all()

    return PaginatedTicketsResponse(
        items=[_to_ticket_out(t) for t in tickets],
        total=total,
        page=page,
        page_size=page_size,
        status_counts=status_counts,
    )


async def create_ticket(db: AsyncSession, payload: TicketCreate, actor: User) -> TicketDetailOut:
    # Validate linked hardware asset
    if payload.hardware_asset_id is not None:
        asset = (
            await db.execute(
                select(HardwareAsset).where(HardwareAsset.id == payload.hardware_asset_id)
            )
        ).scalar_one_or_none()
        if asset is None:
            raise NotFoundError("연결할 하드웨어 자산을 찾을 수 없습니다.", code="ASSET_NOT_FOUND")
        if actor.role == UserRole.EMPLOYEE.value and asset.current_user_id != actor.id:
            raise ForbiddenError("본인에게 지급된 장비만 티켓에 연결할 수 있습니다.")

    if payload.software_license_id is not None:
        lic = (
            await db.execute(
                select(SoftwareLicense).where(SoftwareLicense.id == payload.software_license_id)
            )
        ).scalar_one_or_none()
        if lic is None:
            raise NotFoundError(
                "연결할 소프트웨어 라이선스를 찾을 수 없습니다.", code="LICENSE_NOT_FOUND"
            )

    if payload.target_user_id is not None:
        target_user = (
            await db.execute(select(User).where(User.id == payload.target_user_id))
        ).scalar_one_or_none()
        if target_user is None:
            raise NotFoundError("대상 임직원을 찾을 수 없습니다.", code="USER_NOT_FOUND")

    now = datetime.now(UTC)
    ticket_number = await _generate_ticket_number(db, now)
    policy = await _get_sla_policy(db, payload.priority.value)
    holidays = await _get_holiday_set(db)

    sla_response_due = None
    sla_resolution_due = None
    if policy is not None:
        sla_response_due = add_sla_minutes(
            now,
            policy.first_response_minutes,
            business_hours_only=policy.business_hours_only,
            holidays=holidays,
        )
        sla_resolution_due = add_sla_minutes(
            now,
            policy.resolution_minutes,
            business_hours_only=policy.business_hours_only,
            holidays=holidays,
        )

    ticket = Ticket(
        ticket_number=ticket_number,
        type=payload.type.value,
        category=payload.category.value,
        priority=payload.priority.value,
        status=TicketStatus.OPEN.value,
        title=payload.title.strip(),
        description=payload.description.strip(),
        requester_id=actor.id,
        target_user_id=payload.target_user_id,
        hardware_asset_id=payload.hardware_asset_id,
        software_license_id=payload.software_license_id,
        sla_policy_id=policy.id if policy else None,
        sla_response_due_at=sla_response_due,
        sla_resolution_due_at=sla_resolution_due,
    )
    db.add(ticket)
    await db.flush()

    await _auto_generate_checklists(db, ticket)

    # Notify IT staff on urgent (P1) tickets (DB + SSE + optional Slack)
    if payload.priority == TicketPriority.P1:
        staff_users = (
            (
                await db.execute(
                    select(User).where(User.role.in_([UserRole.AGENT.value, UserRole.ADMIN.value]))
                )
            )
            .scalars()
            .all()
        )
        for staff in staff_users:
            if staff.id != actor.id:
                await create_and_push_notification(
                    db,
                    user_id=staff.id,
                    notif_type=NotificationType.SLA_WARNING.value,
                    title="긴급(P1) 티켓이 접수되었습니다",
                    message=f"{ticket.ticket_number}: {ticket.title}",
                    link_url=f"/tickets/{ticket.id}",
                )
        await send_slack_webhook(
            f"긴급(P1) 티켓 접수 — {ticket.ticket_number}",
            f"*{ticket.title}*\n요청자: {actor.name}",
            link_path=f"/tickets/{ticket.id}",
        )

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="TICKET",
        target_id=ticket.id,
        action="CREATE",
        before_state=None,
        after_state=_ticket_snapshot(ticket),
    )
    await db.commit()
    loaded = await _load_ticket_detail_entity(db, ticket.id)
    return _build_detail_out(loaded, actor)


async def get_ticket_detail(db: AsyncSession, ticket_id: int, actor: User) -> TicketDetailOut:
    ticket = await _load_ticket_detail_entity(db, ticket_id)
    _assert_ticket_access(ticket, actor)
    return _build_detail_out(ticket, actor)


async def assign_ticket(
    db: AsyncSession, ticket_id: int, payload: TicketAssignRequest, actor: User
) -> TicketDetailOut:
    ticket = await _load_ticket_detail_entity(db, ticket_id)
    before = _ticket_snapshot(ticket)

    if payload.assignee_id is not None:
        assignee = (
            await db.execute(select(User).where(User.id == payload.assignee_id))
        ).scalar_one_or_none()
        if assignee is None:
            raise NotFoundError("배정할 담당자를 찾을 수 없습니다.", code="USER_NOT_FOUND")
        if assignee.role not in {UserRole.AGENT.value, UserRole.ADMIN.value}:
            raise BadRequestError("IT 담당자(AGENT) 또는 관리자(ADMIN)에게만 배정할 수 있습니다.")
        ticket.assignee_id = assignee.id
        if assignee.id != actor.id:
            db.add(
                Notification(
                    user_id=assignee.id,
                    type=NotificationType.TICKET_ASSIGNED.value,
                    title="티켓이 배정되었습니다",
                    message=f"{ticket.ticket_number}: {ticket.title}",
                    link_url=f"/tickets/{ticket.id}",
                )
            )
    else:
        ticket.assignee_id = None

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="TICKET",
        target_id=ticket.id,
        action="ASSIGN",
        before_state=before,
        after_state=_ticket_snapshot(ticket),
    )
    await db.commit()
    loaded = await _load_ticket_detail_entity(db, ticket.id)
    return _build_detail_out(loaded, actor)


async def _apply_status_transition(
    db: AsyncSession,
    ticket: Ticket,
    next_status: TicketStatus,
    actor: User,
) -> None:
    current = ticket.status
    target = next_status.value

    if current == target:
        return

    allowed = ALLOWED_TICKET_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise ConflictError(
            f"티켓 상태를 {current}에서 {target}(으)로 변경할 수 없습니다.",
            code="INVALID_TICKET_TRANSITION",
        )

    if actor.role == UserRole.EMPLOYEE.value:
        if ticket.requester_id != actor.id:
            raise ForbiddenError("본인이 등록한 티켓만 상태를 변경할 수 있습니다.")
        if (current, target) not in EMPLOYEE_ALLOWED_TRANSITIONS:
            raise ForbiddenError("일반 임직원은 해당 상태로 변경할 권한이 없습니다.")

    # Guard: cannot resolve ticket with incomplete checklists
    if target == TicketStatus.RESOLVED.value:
        incomplete = [item for item in ticket.checklists if not item.is_completed]
        if incomplete:
            raise BadRequestError(
                f"미완료 체크리스트 항목이 {len(incomplete)}건 남아 있어 해결 완료 처리할 수 없습니다.",
                code="INCOMPLETE_CHECKLIST",
            )

    now = datetime.now(UTC)
    holidays = await _get_holiday_set(db)
    business_hours_only = ticket.sla_policy.business_hours_only if ticket.sla_policy else True

    # Resume SLA if leaving WAITING_FOR_USER
    if current == TicketStatus.WAITING_FOR_USER.value and ticket.sla_paused_at is not None:
        paused_mins = calculate_elapsed_sla_minutes(
            ticket.sla_paused_at,
            now,
            business_hours_only=business_hours_only,
            holidays=holidays,
        )
        ticket.sla_paused_total_minutes += paused_mins
        if ticket.sla_resolution_due_at is not None and paused_mins > 0:
            ticket.sla_resolution_due_at = add_sla_minutes(
                ticket.sla_resolution_due_at,
                paused_mins,
                business_hours_only=business_hours_only,
                holidays=holidays,
            )
        ticket.sla_paused_at = None

    # Pause SLA if entering WAITING_FOR_USER
    if target == TicketStatus.WAITING_FOR_USER.value:
        ticket.sla_paused_at = now

    # Track first response when staff starts working
    if (
        actor.role in {UserRole.AGENT.value, UserRole.ADMIN.value}
        and target == TicketStatus.IN_PROGRESS.value
        and ticket.first_responded_at is None
    ):
        ticket.first_responded_at = now
        if ticket.assignee_id is None:
            ticket.assignee_id = actor.id

    if target == TicketStatus.RESOLVED.value:
        ticket.resolved_at = now
    elif target == TicketStatus.CLOSED.value:
        ticket.closed_at = now
    elif target == TicketStatus.IN_PROGRESS.value and current == TicketStatus.RESOLVED.value:
        ticket.resolved_at = None

    ticket.status = target


async def change_ticket_status(
    db: AsyncSession, ticket_id: int, payload: TicketStatusChangeRequest, actor: User
) -> TicketDetailOut:
    ticket = await _load_ticket_detail_entity(db, ticket_id)
    _assert_ticket_access(ticket, actor)

    before = _ticket_snapshot(ticket)
    await _apply_status_transition(db, ticket, payload.status, actor)

    if payload.note.strip():
        db.add(
            TicketComment(
                ticket_id=ticket.id,
                author_id=actor.id,
                content=payload.note.strip(),
                is_internal=False,
            )
        )

    # Notify counterparty
    notify_user_id = ticket.requester_id if actor.id != ticket.requester_id else ticket.assignee_id
    if notify_user_id:
        db.add(
            Notification(
                user_id=notify_user_id,
                type=NotificationType.STATUS_CHANGED.value,
                title=f"티켓 상태가 {ticket.status}(으)로 변경되었습니다",
                message=f"{ticket.ticket_number}: {ticket.title}",
                link_url=f"/tickets/{ticket.id}",
            )
        )

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="TICKET",
        target_id=ticket.id,
        action="STATUS_CHANGE",
        before_state=before,
        after_state=_ticket_snapshot(ticket),
    )
    await db.commit()
    loaded = await _load_ticket_detail_entity(db, ticket.id)
    return _build_detail_out(loaded, actor)


async def change_ticket_priority(
    db: AsyncSession, ticket_id: int, payload: TicketPriorityChangeRequest, actor: User
) -> TicketDetailOut:
    ticket = await _load_ticket_detail_entity(db, ticket_id)
    before = _ticket_snapshot(ticket)

    policy = await _get_sla_policy(db, payload.priority.value)
    holidays = await _get_holiday_set(db)

    ticket.priority = payload.priority.value
    if policy is not None:
        ticket.sla_policy_id = policy.id
        base_time = ticket.created_at
        ticket.sla_response_due_at = add_sla_minutes(
            base_time,
            policy.first_response_minutes,
            business_hours_only=policy.business_hours_only,
            holidays=holidays,
        )
        ticket.sla_resolution_due_at = add_sla_minutes(
            base_time,
            policy.resolution_minutes + ticket.sla_paused_total_minutes,
            business_hours_only=policy.business_hours_only,
            holidays=holidays,
        )

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="TICKET",
        target_id=ticket.id,
        action="UPDATE",
        before_state=before,
        after_state=_ticket_snapshot(ticket),
    )
    await db.commit()
    loaded = await _load_ticket_detail_entity(db, ticket.id)
    return _build_detail_out(loaded, actor)


async def add_ticket_comment(
    db: AsyncSession, ticket_id: int, payload: TicketCommentCreate, actor: User
) -> TicketDetailOut:
    ticket = await _load_ticket_detail_entity(db, ticket_id)
    _assert_ticket_access(ticket, actor)

    if payload.is_internal and actor.role == UserRole.EMPLOYEE.value:
        raise ForbiddenError("담당자 전용 내부 메모는 IT 담당자 또는 관리자만 작성할 수 있습니다.")

    now = datetime.now(UTC)
    db.add(
        TicketComment(
            ticket_id=ticket.id,
            author_id=actor.id,
            content=payload.content.strip(),
            is_internal=payload.is_internal,
        )
    )

    # First public response by staff records FRT
    if (
        not payload.is_internal
        and actor.role in {UserRole.AGENT.value, UserRole.ADMIN.value}
        and ticket.first_responded_at is None
    ):
        ticket.first_responded_at = now

    # Requester replying while WAITING_FOR_USER automatically resumes SLA
    if actor.id == ticket.requester_id and ticket.status == TicketStatus.WAITING_FOR_USER.value:
        await _apply_status_transition(db, ticket, TicketStatus.IN_PROGRESS, actor)

    if not payload.is_internal:
        notify_user_id = (
            ticket.requester_id if actor.id != ticket.requester_id else ticket.assignee_id
        )
        if notify_user_id:
            db.add(
                Notification(
                    user_id=notify_user_id,
                    type=NotificationType.COMMENT_ADDED.value,
                    title="티켓에 새 댓글이 등록되었습니다",
                    message=f"{ticket.ticket_number} — {actor.name}: {payload.content.strip()[:80]}",
                    link_url=f"/tickets/{ticket.id}",
                )
            )

    await db.commit()
    loaded = await _load_ticket_detail_entity(db, ticket.id)
    return _build_detail_out(loaded, actor)


async def toggle_checklist_item(
    db: AsyncSession,
    ticket_id: int,
    item_id: int,
    payload: TicketChecklistToggleRequest,
    actor: User,
) -> TicketDetailOut:
    item = (
        await db.execute(
            select(TicketChecklist).where(
                TicketChecklist.id == item_id,
                TicketChecklist.ticket_id == ticket_id,
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise NotFoundError("체크리스트 항목을 찾을 수 없습니다.", code="CHECKLIST_NOT_FOUND")

    item.is_completed = payload.is_completed
    if payload.is_completed:
        item.completed_by = actor.id
        item.completed_at = datetime.now(UTC)
    else:
        item.completed_by = None
        item.completed_at = None

    await db.commit()
    loaded = await _load_ticket_detail_entity(db, ticket_id)
    return _build_detail_out(loaded, actor)


async def add_checklist_item(
    db: AsyncSession,
    ticket_id: int,
    payload: TicketChecklistAddRequest,
    actor: User,
) -> TicketDetailOut:
    ticket = await _load_ticket_detail_entity(db, ticket_id)
    next_order = max((i.sort_order for i in ticket.checklists), default=0) + 1
    db.add(
        TicketChecklist(
            ticket_id=ticket.id,
            title=payload.title.strip(),
            item_type=payload.item_type.value,
            sort_order=next_order,
        )
    )
    await db.commit()
    loaded = await _load_ticket_detail_entity(db, ticket_id)
    return _build_detail_out(loaded, actor)


async def submit_csat(
    db: AsyncSession, ticket_id: int, payload: TicketCsatRequest, actor: User
) -> TicketDetailOut:
    ticket = await _load_ticket_detail_entity(db, ticket_id)
    if ticket.requester_id != actor.id:
        raise ForbiddenError("만족도 평가는 티켓 요청자 본인만 등록할 수 있습니다.")
    if ticket.status not in {TicketStatus.RESOLVED.value, TicketStatus.CLOSED.value}:
        raise BadRequestError("해결 완료(RESOLVED) 또는 종료(CLOSED)된 티켓만 평가할 수 있습니다.")

    ticket.csat_score = payload.csat_score
    await db.commit()
    loaded = await _load_ticket_detail_entity(db, ticket_id)
    return _build_detail_out(loaded, actor)


async def upload_attachment(
    db: AsyncSession,
    ticket_id: int,
    *,
    filename: str,
    content_type: str,
    content: bytes,
    actor: User,
    storage: StorageProvider,
) -> AttachmentOut:
    ticket = await _load_ticket_detail_entity(db, ticket_id)
    _assert_ticket_access(ticket, actor)

    if len(content) == 0:
        raise BadRequestError("빈 파일은 업로드할 수 없습니다.")
    if len(content) > MAX_ATTACHMENT_BYTES:
        raise BadRequestError("첨부파일은 최대 5MB까지 업로드할 수 있습니다.")

    safe_name = filename.replace("/", "_").replace("\\", "_").strip() or "attachment"
    storage_key = f"tickets/{ticket.id}/{uuid.uuid4().hex}_{safe_name}"
    await storage.save(storage_key, content, content_type)

    att = Attachment(
        ticket_id=ticket.id,
        uploader_id=actor.id,
        original_filename=safe_name,
        storage_key=storage_key,
        content_type=content_type or "application/octet-stream",
        size_bytes=len(content),
    )
    db.add(att)
    await db.commit()
    await db.refresh(att)
    return AttachmentOut.model_validate(att)


async def download_attachment(
    db: AsyncSession,
    ticket_id: int,
    attachment_id: int,
    actor: User,
    storage: StorageProvider,
) -> tuple[Attachment, bytes]:
    ticket = await _load_ticket_detail_entity(db, ticket_id)
    _assert_ticket_access(ticket, actor)

    att = (
        await db.execute(
            select(Attachment).where(
                Attachment.id == attachment_id,
                Attachment.ticket_id == ticket_id,
            )
        )
    ).scalar_one_or_none()
    if att is None:
        raise NotFoundError("첨부파일을 찾을 수 없습니다.", code="ATTACHMENT_NOT_FOUND")

    data = await storage.read(att.storage_key)
    return att, data
