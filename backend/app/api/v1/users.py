from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.user import User, UserRole
from app.schemas.auth import UserSummary

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserSummary)
async def read_current_user(current_user: User = Depends(get_current_user)) -> UserSummary:
    return UserSummary.model_validate(current_user)


@router.get("", response_model=list[UserSummary])
async def list_users(
    keyword: str | None = Query(default=None, max_length=100),
    role: UserRole | None = Query(default=None),
    _: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[UserSummary]:
    stmt = select(User).options(selectinload(User.department)).order_by(User.id.asc())
    if role is not None:
        stmt = stmt.where(User.role == role.value)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(or_(User.name.ilike(pattern), User.email.ilike(pattern)))

    users = (await db.execute(stmt)).scalars().all()
    return [UserSummary.model_validate(u) for u in users]
