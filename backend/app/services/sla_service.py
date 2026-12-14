from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.sla import Holiday, SlaPolicy, TicketPriority
from app.models.user import User
from app.schemas.ticket import HolidayCreate, HolidayOut, SlaPolicyOut, SlaPolicyUpdate
from app.services.audit_service import record_audit_log


async def list_sla_policies(db: AsyncSession) -> list[SlaPolicyOut]:
    rows = (await db.execute(select(SlaPolicy).order_by(SlaPolicy.priority.asc()))).scalars().all()
    return [SlaPolicyOut.model_validate(r) for r in rows]


async def update_sla_policy(
    db: AsyncSession, priority: TicketPriority, payload: SlaPolicyUpdate, actor: User
) -> SlaPolicyOut:
    if payload.resolution_minutes < payload.first_response_minutes:
        raise BadRequestError("해결 목표 시간은 최초 응답 목표 시간보다 크거나 같아야 합니다.")

    policy = (
        await db.execute(select(SlaPolicy).where(SlaPolicy.priority == priority.value))
    ).scalar_one_or_none()
    if policy is None:
        raise NotFoundError("SLA 정책을 찾을 수 없습니다.", code="SLA_POLICY_NOT_FOUND")

    before = {
        "first_response_minutes": policy.first_response_minutes,
        "resolution_minutes": policy.resolution_minutes,
        "business_hours_only": policy.business_hours_only,
    }
    policy.first_response_minutes = payload.first_response_minutes
    policy.resolution_minutes = payload.resolution_minutes
    policy.business_hours_only = payload.business_hours_only

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="SLA",
        target_id=policy.id,
        action="UPDATE",
        before_state=before,
        after_state=payload.model_dump(),
    )
    await db.commit()
    await db.refresh(policy)
    return SlaPolicyOut.model_validate(policy)


async def list_holidays(db: AsyncSession) -> list[HolidayOut]:
    rows = (await db.execute(select(Holiday).order_by(Holiday.holiday_date.asc()))).scalars().all()
    return [HolidayOut.model_validate(r) for r in rows]


async def create_holiday(db: AsyncSession, payload: HolidayCreate, actor: User) -> HolidayOut:
    holiday = Holiday(holiday_date=payload.holiday_date, name=payload.name.strip())
    db.add(holiday)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError("이미 등록된 공휴일 날짜입니다.", code="DUPLICATE_HOLIDAY") from exc

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="SLA",
        target_id=int(payload.holiday_date.strftime("%Y%m%d")),
        action="CREATE",
        before_state=None,
        after_state={"holiday_date": payload.holiday_date.isoformat(), "name": holiday.name},
    )
    await db.commit()
    return HolidayOut.model_validate(holiday)


async def delete_holiday(db: AsyncSession, target_date: date, actor: User) -> None:
    holiday = (
        await db.execute(select(Holiday).where(Holiday.holiday_date == target_date))
    ).scalar_one_or_none()
    if holiday is None:
        raise NotFoundError("해당 공휴일을 찾을 수 없습니다.", code="HOLIDAY_NOT_FOUND")

    before = {"holiday_date": holiday.holiday_date.isoformat(), "name": holiday.name}
    await db.delete(holiday)
    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="SLA",
        target_id=int(target_date.strftime("%Y%m%d")),
        action="DELETE",
        before_state=before,
        after_state=None,
    )
    await db.commit()
