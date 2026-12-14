from datetime import date

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.sla import TicketPriority
from app.models.user import User, UserRole
from app.schemas.ticket import HolidayCreate, HolidayOut, SlaPolicyOut, SlaPolicyUpdate
from app.services import sla_service

router = APIRouter(prefix="/admin", tags=["SLA Policies & Holidays"])


@router.get("/sla-policies", response_model=list[SlaPolicyOut])
async def list_sla_policies(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SlaPolicyOut]:
    return await sla_service.list_sla_policies(db)


@router.patch("/sla-policies/{priority}", response_model=SlaPolicyOut)
async def update_sla_policy(
    priority: TicketPriority,
    payload: SlaPolicyUpdate,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SlaPolicyOut:
    return await sla_service.update_sla_policy(db, priority, payload, actor)


@router.get("/holidays", response_model=list[HolidayOut])
async def list_holidays(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[HolidayOut]:
    return await sla_service.list_holidays(db)


@router.post("/holidays", response_model=HolidayOut, status_code=status.HTTP_201_CREATED)
async def create_holiday(
    payload: HolidayCreate,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> HolidayOut:
    return await sla_service.create_holiday(db, payload, actor)


@router.delete("/holidays/{target_date}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_holiday(
    target_date: date,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await sla_service.delete_holiday(db, target_date, actor)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
