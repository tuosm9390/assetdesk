from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.sla import TicketPriority
from app.models.ticket import ChecklistItemType, TicketCategory, TicketStatus, TicketType
from app.schemas.auth import UserSummary


class TicketCreate(BaseModel):
    type: TicketType = TicketType.INCIDENT
    category: TicketCategory = TicketCategory.HARDWARE
    priority: TicketPriority = TicketPriority.P3
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=5000)
    target_user_id: int | None = None
    hardware_asset_id: int | None = None
    software_license_id: int | None = None


class TicketAssignRequest(BaseModel):
    assignee_id: int | None = None


class TicketStatusChangeRequest(BaseModel):
    status: TicketStatus
    note: str = Field(default="", max_length=1000)


class TicketPriorityChangeRequest(BaseModel):
    priority: TicketPriority


class TicketCommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    is_internal: bool = False


class TicketChecklistToggleRequest(BaseModel):
    is_completed: bool


class TicketChecklistAddRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    item_type: ChecklistItemType = ChecklistItemType.MANUAL


class TicketCsatRequest(BaseModel):
    csat_score: int = Field(ge=1, le=5)


class TicketHardwareSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_tag: str
    name: str
    category: str
    status: str


class TicketLicenseSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    vendor: str
    plan_name: str


class TicketChecklistOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    title: str
    item_type: str
    ref_id: int | None = None
    is_completed: bool
    completed_by: int | None = None
    completed_at: datetime | None = None
    sort_order: int


class TicketCommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    author_id: int
    content: str
    is_internal: bool
    created_at: datetime
    author: UserSummary | None = None


class AttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    uploader_id: int
    original_filename: str
    content_type: str
    size_bytes: int
    created_at: datetime


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_number: str
    type: str
    category: str
    priority: str
    status: str
    title: str
    description: str
    requester_id: int
    assignee_id: int | None = None
    target_user_id: int | None = None
    hardware_asset_id: int | None = None
    software_license_id: int | None = None
    first_responded_at: datetime | None = None
    sla_response_due_at: datetime | None = None
    sla_resolution_due_at: datetime | None = None
    sla_paused_at: datetime | None = None
    sla_paused_total_minutes: int
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    csat_score: int | None = None
    created_at: datetime
    updated_at: datetime

    requester: UserSummary | None = None
    assignee: UserSummary | None = None
    target_user: UserSummary | None = None
    hardware_asset: TicketHardwareSummary | None = None
    software_license: TicketLicenseSummary | None = None

    sla_status: str = "ON_TRACK"
    sla_remaining_minutes: int | None = None
    checklist_total: int = 0
    checklist_completed: int = 0


class TicketDetailOut(TicketOut):
    checklists: list[TicketChecklistOut] = []
    comments: list[TicketCommentOut] = []
    attachments: list[AttachmentOut] = []


class PaginatedTicketsResponse(BaseModel):
    items: list[TicketOut]
    total: int
    page: int
    page_size: int
    status_counts: dict[str, int]


class SlaPolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    priority: str
    first_response_minutes: int
    resolution_minutes: int
    business_hours_only: bool


class SlaPolicyUpdate(BaseModel):
    first_response_minutes: int = Field(ge=5, le=10080)
    resolution_minutes: int = Field(ge=15, le=43200)
    business_hours_only: bool


class HolidayOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    holiday_date: date
    name: str


class HolidayCreate(BaseModel):
    holiday_date: date
    name: str = Field(min_length=1, max_length=100)
