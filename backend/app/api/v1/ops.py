import asyncio
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.core.security import decode_access_token, get_current_user, require_roles
from app.models.user import User, UserRole, UserStatus
from app.schemas.ops import (
    DashboardSummaryResponse,
    NotificationListResponse,
    NotificationOut,
    PaginatedAuditLogsResponse,
)
from app.services import notification_service, ops_service
from app.services.notification_service import notification_broker

router = APIRouter(tags=["Dashboard, Notifications & Audit"])


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    _: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> DashboardSummaryResponse:
    return await ops_service.get_dashboard_summary(db)


@router.get("/notifications", response_model=NotificationListResponse)
async def list_notifications(
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationListResponse:
    return await notification_service.list_notifications(db, current_user.id, limit=limit)


@router.patch("/notifications/{notification_id}/read", response_model=NotificationOut)
async def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationOut:
    return await notification_service.mark_notification_read(db, notification_id, current_user.id)


@router.post("/notifications/read-all")
async def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, int]:
    updated = await notification_service.mark_all_notifications_read(db, current_user.id)
    return {"updated": updated}


@router.get("/notifications/stream")
async def stream_notifications(
    request: Request,
    token: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """SSE(Server-Sent Events) 실시간 알림 스트림 (Bearer 헤더 또는 EventSource용 ?token= 지원)."""
    raw_token = token
    auth_header = request.headers.get("authorization", "")
    if not raw_token and auth_header.lower().startswith("bearer "):
        raw_token = auth_header[7:].strip()
    if not raw_token:
        raise UnauthorizedError("SSE 스트림 연결을 위한 토큰이 필요합니다.")

    payload = decode_access_token(raw_token)
    user_id = int(payload["sub"])
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None or user.status == UserStatus.INACTIVE.value:
        raise UnauthorizedError("유효하지 않은 사용자입니다.")

    queue = notification_broker.subscribe(user.id)

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            yield 'event: connected\ndata: {"status":"connected"}\n\n'
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event_data = await asyncio.wait_for(queue.get(), timeout=25.0)
                    yield event_data
                except TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            notification_broker.unsubscribe(user.id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/audit-logs", response_model=PaginatedAuditLogsResponse)
async def list_audit_logs(
    target_type: str | None = Query(default=None),
    action: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedAuditLogsResponse:
    return await ops_service.list_audit_logs(
        db,
        target_type=target_type,
        action=action,
        page=page,
        page_size=page_size,
    )
