from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.sla import TicketPriority
from app.models.ticket import TicketStatus, TicketType
from app.models.user import User, UserRole
from app.schemas.ticket import (
    AttachmentOut,
    PaginatedTicketsResponse,
    TicketAssignRequest,
    TicketChecklistAddRequest,
    TicketChecklistToggleRequest,
    TicketCommentCreate,
    TicketCreate,
    TicketCsatRequest,
    TicketDetailOut,
    TicketPriorityChangeRequest,
    TicketStatusChangeRequest,
)
from app.services import ticket_service
from app.storage.base import StorageProvider
from app.storage.factory import get_storage_provider

router = APIRouter(prefix="/tickets", tags=["IT Helpdesk Tickets (ITSM)"])


@router.get("", response_model=PaginatedTicketsResponse)
async def list_tickets(
    ticket_status: TicketStatus | None = Query(default=None, alias="status"),
    priority: TicketPriority | None = Query(default=None),
    ticket_type: TicketType | None = Query(default=None, alias="type"),
    assignee_id: int | None = Query(default=None),
    unassigned_only: bool = Query(default=False),
    keyword: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedTicketsResponse:
    return await ticket_service.list_tickets(
        db,
        current_user,
        status=ticket_status,
        priority=priority,
        ticket_type=ticket_type,
        assignee_id=assignee_id,
        unassigned_only=unassigned_only,
        keyword=keyword,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=TicketDetailOut, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    payload: TicketCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TicketDetailOut:
    return await ticket_service.create_ticket(db, payload, current_user)


@router.get("/{ticket_id}", response_model=TicketDetailOut)
async def get_ticket_detail(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TicketDetailOut:
    return await ticket_service.get_ticket_detail(db, ticket_id, current_user)


@router.patch("/{ticket_id}/assign", response_model=TicketDetailOut)
async def assign_ticket(
    ticket_id: int,
    payload: TicketAssignRequest,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> TicketDetailOut:
    return await ticket_service.assign_ticket(db, ticket_id, payload, actor)


@router.patch("/{ticket_id}/status", response_model=TicketDetailOut)
async def change_ticket_status(
    ticket_id: int,
    payload: TicketStatusChangeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TicketDetailOut:
    return await ticket_service.change_ticket_status(db, ticket_id, payload, current_user)


@router.patch("/{ticket_id}/priority", response_model=TicketDetailOut)
async def change_ticket_priority(
    ticket_id: int,
    payload: TicketPriorityChangeRequest,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> TicketDetailOut:
    return await ticket_service.change_ticket_priority(db, ticket_id, payload, actor)


@router.post(
    "/{ticket_id}/comments", response_model=TicketDetailOut, status_code=status.HTTP_201_CREATED
)
async def add_ticket_comment(
    ticket_id: int,
    payload: TicketCommentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TicketDetailOut:
    return await ticket_service.add_ticket_comment(db, ticket_id, payload, current_user)


@router.post(
    "/{ticket_id}/checklists", response_model=TicketDetailOut, status_code=status.HTTP_201_CREATED
)
async def add_checklist_item(
    ticket_id: int,
    payload: TicketChecklistAddRequest,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> TicketDetailOut:
    return await ticket_service.add_checklist_item(db, ticket_id, payload, actor)


@router.patch("/{ticket_id}/checklists/{item_id}", response_model=TicketDetailOut)
async def toggle_checklist_item(
    ticket_id: int,
    item_id: int,
    payload: TicketChecklistToggleRequest,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> TicketDetailOut:
    return await ticket_service.toggle_checklist_item(db, ticket_id, item_id, payload, actor)


@router.post("/{ticket_id}/csat", response_model=TicketDetailOut)
async def submit_csat(
    ticket_id: int,
    payload: TicketCsatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TicketDetailOut:
    return await ticket_service.submit_csat(db, ticket_id, payload, current_user)


@router.post(
    "/{ticket_id}/attachments", response_model=AttachmentOut, status_code=status.HTTP_201_CREATED
)
async def upload_attachment(
    ticket_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    storage: StorageProvider = Depends(get_storage_provider),
) -> AttachmentOut:
    content = await file.read()
    return await ticket_service.upload_attachment(
        db,
        ticket_id,
        filename=file.filename or "attachment",
        content_type=file.content_type or "application/octet-stream",
        content=content,
        actor=current_user,
        storage=storage,
    )


@router.get("/{ticket_id}/attachments/{attachment_id}/download")
async def download_attachment(
    ticket_id: int,
    attachment_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    storage: StorageProvider = Depends(get_storage_provider),
) -> Response:
    att, data = await ticket_service.download_attachment(
        db, ticket_id, attachment_id, current_user, storage
    )
    encoded_name = quote(att.original_filename)
    return Response(
        content=data,
        media_type=att.content_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded_name}"},
    )
