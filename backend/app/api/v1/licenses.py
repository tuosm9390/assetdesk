from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.license import LicenseStatus
from app.models.user import User, UserRole
from app.schemas.license import (
    LicenseAssignRequest,
    LicenseListSummary,
    LicenseRevokeRequest,
    MyLicenseOut,
    SoftwareLicenseCreate,
    SoftwareLicenseDetailOut,
    SoftwareLicenseOut,
    SoftwareLicenseUpdate,
)
from app.services import license_service

router = APIRouter(prefix="/licenses", tags=["Software Licenses (ITAM)"])


@router.get("", response_model=LicenseListSummary)
async def list_licenses(
    license_status: LicenseStatus | None = Query(default=None, alias="status"),
    keyword: str | None = Query(default=None, max_length=100),
    _: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> LicenseListSummary:
    return await license_service.list_software_licenses(db, status=license_status, keyword=keyword)


@router.get("/my", response_model=list[MyLicenseOut])
async def list_my_licenses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[MyLicenseOut]:
    return await license_service.list_my_licenses(db, current_user.id)


@router.get("/export/csv")
async def export_licenses_csv(
    license_status: LicenseStatus | None = Query(default=None, alias="status"),
    keyword: str | None = Query(default=None, max_length=100),
    _: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> Response:
    csv_content = await license_service.export_licenses_csv(
        db, status=license_status, keyword=keyword
    )
    return Response(
        content=csv_content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="assetdesk_software_licenses.csv"'},
    )


@router.post("", response_model=SoftwareLicenseOut, status_code=status.HTTP_201_CREATED)
async def create_license(
    payload: SoftwareLicenseCreate,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SoftwareLicenseOut:
    return await license_service.create_software_license(db, payload, actor)


@router.get("/{license_id}", response_model=SoftwareLicenseDetailOut)
async def get_license_detail(
    license_id: int,
    _: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SoftwareLicenseDetailOut:
    return await license_service.get_software_license_detail(db, license_id)


@router.patch("/{license_id}", response_model=SoftwareLicenseOut)
async def update_license(
    license_id: int,
    payload: SoftwareLicenseUpdate,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SoftwareLicenseOut:
    return await license_service.update_software_license(db, license_id, payload, actor)


@router.post("/{license_id}/assign", response_model=SoftwareLicenseDetailOut)
async def assign_license(
    license_id: int,
    payload: LicenseAssignRequest,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SoftwareLicenseDetailOut:
    return await license_service.assign_license_seat(db, license_id, payload, actor)


@router.post("/{license_id}/revoke", response_model=SoftwareLicenseDetailOut)
async def revoke_license(
    license_id: int,
    payload: LicenseRevokeRequest,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SoftwareLicenseDetailOut:
    return await license_service.revoke_license_seat(db, license_id, payload, actor)
