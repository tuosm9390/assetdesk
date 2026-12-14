import asyncio
import json
import logging
from collections import defaultdict
from typing import Any

import httpx
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.models.ops import Notification
from app.schemas.ops import NotificationListResponse, NotificationOut

logger = logging.getLogger(__name__)


class NotificationBroker:
    """FastAPI 인메모리 SSE pub/sub 브로커 (사용자별 asyncio.Queue 관리)."""

    def __init__(self) -> None:
        self._subscribers: dict[int, set[asyncio.Queue[str]]] = defaultdict(set)

    def subscribe(self, user_id: int) -> asyncio.Queue[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=50)
        self._subscribers[user_id].add(queue)
        return queue

    def unsubscribe(self, user_id: int, queue: asyncio.Queue[str]) -> None:
        queues = self._subscribers.get(user_id)
        if queues is not None:
            queues.discard(queue)
            if not queues:
                self._subscribers.pop(user_id, None)

    def publish(self, user_id: int, event_name: str, payload: dict[str, Any]) -> None:
        queues = self._subscribers.get(user_id)
        if not queues:
            return
        serialized = (
            f"event: {event_name}\ndata: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"
        )
        for queue in list(queues):
            try:
                queue.put_nowait(serialized)
            except asyncio.QueueFull:
                # 느린 소비자는 가장 오래된 이벤트를 비우고 최신 알림을 전달
                try:
                    queue.get_nowait()
                    queue.put_nowait(serialized)
                except Exception:
                    pass


notification_broker = NotificationBroker()


async def send_slack_webhook(title: str, message: str, *, link_path: str = "") -> None:
    """SLACK_WEBHOOK_URL이 설정된 경우 비동기로 Slack 알림을 전송합니다. 실패해도 본 트랜잭션을 막지 않습니다."""
    settings = get_settings()
    if not settings.slack_webhook_url:
        return

    payload = {
        "text": f"[AssetDesk] {title}",
        "blocks": [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": f"AssetDesk 알림: {title}"},
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"{message}" + (f"\n경로: `{link_path}`" if link_path else ""),
                },
            },
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            await client.post(settings.slack_webhook_url, json=payload)
    except Exception as exc:
        logger.warning("Slack webhook dispatch failed: %s", exc)


async def create_and_push_notification(
    db: AsyncSession,
    *,
    user_id: int,
    notif_type: str,
    title: str,
    message: str,
    link_url: str = "",
) -> Notification:
    notif = Notification(
        user_id=user_id,
        type=notif_type,
        title=title,
        message=message,
        link_url=link_url,
    )
    db.add(notif)
    await db.flush()

    notification_broker.publish(
        user_id,
        "notification",
        NotificationOut.model_validate(notif).model_dump(mode="json"),
    )
    return notif


async def list_notifications(
    db: AsyncSession, user_id: int, *, limit: int = 30
) -> NotificationListResponse:
    items = (
        (
            await db.execute(
                select(Notification)
                .where(Notification.user_id == user_id)
                .order_by(Notification.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )

    unread_count = (
        await db.execute(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        )
    ).scalar_one()

    return NotificationListResponse(
        items=[NotificationOut.model_validate(n) for n in items],
        unread_count=unread_count,
    )


async def mark_notification_read(
    db: AsyncSession, notification_id: int, user_id: int
) -> NotificationOut:
    notif = (
        await db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if notif is None:
        raise NotFoundError("알림을 찾을 수 없습니다.", code="NOTIFICATION_NOT_FOUND")
    notif.is_read = True
    await db.commit()
    await db.refresh(notif)
    return NotificationOut.model_validate(notif)


async def mark_all_notifications_read(db: AsyncSession, user_id: int) -> int:
    result = await db.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    await db.commit()
    return result.rowcount or 0
