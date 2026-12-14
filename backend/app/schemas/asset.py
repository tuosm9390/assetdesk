from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.asset import AssetCategory, AssetStatus, ReturnCondition
from app.schemas.auth import UserSummary


class HardwareAssetCreate(BaseModel):
    asset_tag: str = Field(min_length=2, max_length=50)
    serial_number: str = Field(min_length=2, max_length=100)
    category: AssetCategory
    name: str = Field(min_length=1, max_length=150)
    manufacturer: str = Field(default="", max_length=100)
    model_name: str = Field(default="", max_length=120)
    purchased_at: date | None = None
    warranty_expires_at: date | None = None
    purchase_price: int = Field(default=0, ge=0)
    location: str = Field(default="본사 3층 IT 창고", max_length=120)


class HardwareAssetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    category: AssetCategory | None = None
    manufacturer: str | None = Field(default=None, max_length=100)
    model_name: str | None = Field(default=None, max_length=120)
    purchased_at: date | None = None
    warranty_expires_at: date | None = None
    purchase_price: int | None = Field(default=None, ge=0)
    location: str | None = Field(default=None, max_length=120)


class AssetAssignRequest(BaseModel):
    user_id: int
    location: str | None = Field(default=None, max_length=120)
    note: str = Field(default="", max_length=500)


class AssetReturnRequest(BaseModel):
    return_condition: ReturnCondition = ReturnCondition.GOOD
    next_status: AssetStatus = AssetStatus.IN_STOCK
    location: str = Field(default="본사 3층 IT 창고", max_length=120)
    note: str = Field(default="", max_length=500)


class AssetStatusChangeRequest(BaseModel):
    status: AssetStatus
    location: str | None = Field(default=None, max_length=120)
    note: str = Field(default="", max_length=500)


class AssetAssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_id: int
    user_id: int
    assigned_by: int
    assigned_at: datetime
    returned_at: datetime | None = None
    return_condition: str | None = None
    note: str
    user: UserSummary | None = None
    assigner: UserSummary | None = None


class LinkedTicketSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_number: str
    type: str
    priority: str
    status: str
    title: str
    created_at: datetime


class HardwareAssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_tag: str
    serial_number: str
    category: str
    name: str
    manufacturer: str
    model_name: str
    status: str
    current_user_id: int | None = None
    current_user: UserSummary | None = None
    purchased_at: date | None = None
    warranty_expires_at: date | None = None
    purchase_price: int
    location: str
    created_at: datetime
    updated_at: datetime


class HardwareAssetDetailOut(HardwareAssetOut):
    assignments: list[AssetAssignmentOut] = []
    linked_tickets: list[LinkedTicketSummary] = []


class PaginatedAssetsResponse(BaseModel):
    items: list[HardwareAssetOut]
    total: int
    page: int
    page_size: int
    status_counts: dict[str, int]
