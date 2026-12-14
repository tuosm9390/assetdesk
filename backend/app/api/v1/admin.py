from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError
from app.core.security import get_current_user, require_roles
from app.models import (
    AssetStatus,
    HardwareAsset,
    KbArticle,
    LicenseAssignment,
    SoftwareLicense,
    Ticket,
    TicketPriority,
    TicketStatus,
    User,
    UserRole,
)
from app.schemas.auth import DemoResetResponse, WorkspaceOverviewResponse
from app.services.seed_service import seed_demo_data

router = APIRouter(tags=["Admin & Workspace"])

CLOSED_STATUSES = {TicketStatus.CLOSED.value, TicketStatus.CANCELLED.value}


@router.get("/workspace/overview", response_model=WorkspaceOverviewResponse)
async def get_workspace_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceOverviewResponse:
    my_assets_count = (
        await db.execute(
            select(func.count(HardwareAsset.id)).where(
                HardwareAsset.current_user_id == current_user.id
            )
        )
    ).scalar_one()

    my_licenses_count = (
        await db.execute(
            select(func.count(LicenseAssignment.id)).where(
                LicenseAssignment.user_id == current_user.id,
                LicenseAssignment.revoked_at.is_(None),
            )
        )
    ).scalar_one()

    my_open_tickets_count = (
        await db.execute(
            select(func.count(Ticket.id)).where(
                Ticket.requester_id == current_user.id,
                Ticket.status.not_in(CLOSED_STATUSES),
            )
        )
    ).scalar_one()

    kb_articles_count = (
        await db.execute(select(func.count(KbArticle.id)).where(KbArticle.is_published.is_(True)))
    ).scalar_one()

    if current_user.role == UserRole.EMPLOYEE.value:
        return WorkspaceOverviewResponse(
            role=current_user.role,
            my_assets_count=my_assets_count,
            my_licenses_count=my_licenses_count,
            my_open_tickets_count=my_open_tickets_count,
            kb_articles_count=kb_articles_count,
        )

    total_assets_count = (await db.execute(select(func.count(HardwareAsset.id)))).scalar_one()
    in_stock_assets_count = (
        await db.execute(
            select(func.count(HardwareAsset.id)).where(
                HardwareAsset.status == AssetStatus.IN_STOCK.value
            )
        )
    ).scalar_one()
    open_tickets_count = (
        await db.execute(select(func.count(Ticket.id)).where(Ticket.status.not_in(CLOSED_STATUSES)))
    ).scalar_one()
    urgent_tickets_count = (
        await db.execute(
            select(func.count(Ticket.id)).where(
                Ticket.status.not_in(CLOSED_STATUSES),
                Ticket.priority.in_([TicketPriority.P1.value, TicketPriority.P2.value]),
            )
        )
    ).scalar_one()
    total_licenses_count = (await db.execute(select(func.count(SoftwareLicense.id)))).scalar_one()

    return WorkspaceOverviewResponse(
        role=current_user.role,
        my_assets_count=my_assets_count,
        my_licenses_count=my_licenses_count,
        my_open_tickets_count=my_open_tickets_count,
        total_assets_count=total_assets_count,
        in_stock_assets_count=in_stock_assets_count,
        open_tickets_count=open_tickets_count,
        urgent_tickets_count=urgent_tickets_count,
        total_licenses_count=total_licenses_count,
        kb_articles_count=kb_articles_count,
    )


@router.post("/admin/demo-reset", response_model=DemoResetResponse)
async def reset_demo_data(
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> DemoResetResponse:
    settings = get_settings()
    if not settings.demo_mode:
        raise ForbiddenError("데모 모드가 비활성화되어 초기화할 수 없습니다.", code="DEMO_DISABLED")

    counts = await seed_demo_data(db, force_reset=True)
    return DemoResetResponse(
        status="ok",
        message="데모 데이터가 초기 시나리오로 복구되었습니다.",
        counts=counts,
    )
