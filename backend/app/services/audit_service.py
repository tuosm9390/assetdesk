from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ops import AuditLog


async def record_audit_log(
    db: AsyncSession,
    *,
    actor_id: int | None,
    target_type: str,
    target_id: int,
    action: str,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor_id,
        target_type=target_type,
        target_id=target_id,
        action=action,
        before_state=before_state,
        after_state=after_state,
    )
    db.add(entry)
    return entry
