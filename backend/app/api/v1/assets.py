from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.asset import AssetCategory, AssetStatus
from app.models.user import User, UserRole
from app.schemas.asset import (
    AssetAssignRequest,
    AssetReturnRequest,
    AssetStatusChangeRequest,
    HardwareAssetCreate,
    HardwareAssetDetailOut,
    HardwareAssetOut,
    HardwareAssetUpdate,
    PaginatedAssetsResponse,
)
from app.services import asset_service

router = APIRouter(prefix="/assets", tags=["Hardware Assets (ITAM)"])


@router.get("", response_model=PaginatedAssetsResponse)
async def list_assets(
    asset_status: AssetStatus | None = Query(default=None, alias="status"),
    category: AssetCategory | None = Query(default=None),
    keyword: str | None = Query(default=None, max_length=100),
    user_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedAssetsResponse:
    return await asset_service.list_hardware_assets(
        db,
        status=asset_status,
        category=category.value if category else None,
        keyword=keyword,
        user_id=user_id,
        page=page,
        page_size=page_size,
    )


@router.get("/my", response_model=list[HardwareAssetOut])
async def list_my_assets(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[HardwareAssetOut]:
    return await asset_service.list_my_hardware_assets(db, current_user.id)


@router.get("/export/csv")
async def export_assets_csv(
    asset_status: AssetStatus | None = Query(default=None, alias="status"),
    category: AssetCategory | None = Query(default=None),
    keyword: str | None = Query(default=None, max_length=100),
    _: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> Response:
    csv_content = await asset_service.export_hardware_assets_csv(
        db,
        status=asset_status,
        category=category.value if category else None,
        keyword=keyword,
    )
    return Response(
        content=csv_content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="assetdesk_hardware_assets.csv"'},
    )


@router.post("", response_model=HardwareAssetOut, status_code=status.HTTP_201_CREATED)
async def create_asset(
    payload: HardwareAssetCreate,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> HardwareAssetOut:
    return await asset_service.create_hardware_asset(db, payload, actor)


@router.get("/{asset_id}", response_model=HardwareAssetDetailOut)
async def get_asset_detail(
    asset_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> HardwareAssetDetailOut:
    return await asset_service.get_hardware_asset_detail(db, asset_id, current_user)


@router.patch("/{asset_id}", response_model=HardwareAssetOut)
async def update_asset(
    asset_id: int,
    payload: HardwareAssetUpdate,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> HardwareAssetOut:
    return await asset_service.update_hardware_asset(db, asset_id, payload, actor)


@router.post("/{asset_id}/assign", response_model=HardwareAssetOut)
async def assign_asset(
    asset_id: int,
    payload: AssetAssignRequest,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> HardwareAssetOut:
    return await asset_service.assign_hardware_asset(db, asset_id, payload, actor)


@router.post("/{asset_id}/return", response_model=HardwareAssetOut)
async def return_asset(
    asset_id: int,
    payload: AssetReturnRequest,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> HardwareAssetOut:
    return await asset_service.return_hardware_asset(db, asset_id, payload, actor)


@router.patch("/{asset_id}/status", response_model=HardwareAssetOut)
async def change_asset_status(
    asset_id: int,
    payload: AssetStatusChangeRequest,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> HardwareAssetOut:
    return await asset_service.change_hardware_asset_status(db, asset_id, payload, actor)
