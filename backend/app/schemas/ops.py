from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.ticket import TicketCategory
from app.schemas.auth import UserSummary


class KbArticleCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    category: TicketCategory = TicketCategory.HARDWARE
    tags: str = Field(default="", max_length=300)
    content: str = Field(min_length=5, max_length=20000)
    is_published: bool = True


class KbArticleUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    category: TicketCategory | None = None
    tags: str | None = Field(default=None, max_length=300)
    content: str | None = Field(default=None, min_length=5, max_length=20000)
    is_published: bool | None = None


class KbArticleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    category: str
    tags: str
    content: str
    author_id: int
    author: UserSummary | None = None
    view_count: int
    helpful_count: int
    is_published: bool
    created_at: datetime
    updated_at: datetime


class KbSuggestItem(BaseModel):
    id: int
    title: str
    category: str
    tags: str
    snippet: str
    view_count: int
    helpful_count: int


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    type: str
    title: str
    message: str
    link_url: str
    is_read: bool
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationOut]
    unread_count: int


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: int | None = None
    actor: UserSummary | None = None
    target_type: str
    target_id: int
    action: str
    before_state: dict[str, Any] | None = None
    after_state: dict[str, Any] | None = None
    created_at: datetime


class PaginatedAuditLogsResponse(BaseModel):
    items: list[AuditLogOut]
    total: int
    page: int
    page_size: int


class ChartBucket(BaseModel):
    name: str
    key: str
    value: int


class ExpiringAssetAlert(BaseModel):
    id: int
    asset_tag: str
    name: str
    warranty_expires_at: date
    days_left: int


class ExpiringLicenseAlert(BaseModel):
    id: int
    name: str
    vendor: str
    renewal_date: date
    days_left: int
    used_seats: int
    total_seats: int


class DashboardSummaryResponse(BaseModel):
    open_tickets: int
    urgent_open_tickets: int
    sla_compliance_rate: float
    avg_mttr_minutes: float | None = None
    avg_csat_score: float | None = None
    asset_utilization_rate: float
    monthly_saas_cost: int
    tickets_by_status: list[ChartBucket]
    tickets_by_category: list[ChartBucket]
    assets_by_status: list[ChartBucket]
    expiring_warranties: list[ExpiringAssetAlert]
    expiring_licenses: list[ExpiringLicenseAlert]
