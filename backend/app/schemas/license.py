from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.license import BillingCycle, LicenseStatus, LicenseType
from app.schemas.auth import UserSummary


class SoftwareLicenseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    vendor: str = Field(default="", max_length=120)
    plan_name: str = Field(default="", max_length=100)
    license_type: LicenseType = LicenseType.SEAT_BASED
    total_seats: int = Field(default=1, ge=1)
    cost_per_seat: int = Field(default=0, ge=0)
    billing_cycle: BillingCycle = BillingCycle.ANNUAL
    renewal_date: date | None = None
    notes: str = Field(default="", max_length=2000)


class SoftwareLicenseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    vendor: str | None = Field(default=None, max_length=120)
    plan_name: str | None = Field(default=None, max_length=100)
    license_type: LicenseType | None = None
    total_seats: int | None = Field(default=None, ge=1)
    cost_per_seat: int | None = Field(default=None, ge=0)
    billing_cycle: BillingCycle | None = None
    renewal_date: date | None = None
    status: LicenseStatus | None = None
    notes: str | None = Field(default=None, max_length=2000)


class LicenseAssignRequest(BaseModel):
    user_id: int
    note: str = Field(default="", max_length=500)


class LicenseRevokeRequest(BaseModel):
    user_id: int
    note: str = Field(default="", max_length=500)


class LicenseAssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    license_id: int
    user_id: int
    assigned_by: int
    assigned_at: datetime
    revoked_at: datetime | None = None
    note: str
    user: UserSummary | None = None
    assigner: UserSummary | None = None


class SoftwareLicenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    vendor: str
    plan_name: str
    license_type: str
    total_seats: int
    used_seats: int
    available_seats: int
    cost_per_seat: int
    billing_cycle: str
    monthly_cost_estimate: int
    renewal_date: date | None = None
    days_until_renewal: int | None = None
    status: str
    notes: str
    created_at: datetime
    updated_at: datetime


class SoftwareLicenseDetailOut(SoftwareLicenseOut):
    assignments: list[LicenseAssignmentOut] = []


class MyLicenseOut(BaseModel):
    assignment_id: int
    license_id: int
    name: str
    vendor: str
    plan_name: str
    assigned_at: datetime
    renewal_date: date | None = None
    note: str


class LicenseListSummary(BaseModel):
    items: list[SoftwareLicenseOut]
    total_licenses: int
    total_seats: int
    used_seats: int
    expiring_soon_count: int
    monthly_total_cost: int
