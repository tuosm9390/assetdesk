from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, BigIntType, TimestampMixin, utcnow
from app.models.sla import TicketPriority


class TicketType(StrEnum):
    INCIDENT = "INCIDENT"
    SERVICE_REQUEST = "SERVICE_REQUEST"
    ACCESS_REQUEST = "ACCESS_REQUEST"
    ONBOARDING = "ONBOARDING"
    OFFBOARDING = "OFFBOARDING"


class TicketCategory(StrEnum):
    HARDWARE = "HARDWARE"
    SOFTWARE = "SOFTWARE"
    NETWORK = "NETWORK"
    ACCOUNT = "ACCOUNT"
    SECURITY = "SECURITY"


class TicketStatus(StrEnum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    WAITING_FOR_USER = "WAITING_FOR_USER"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


class ChecklistItemType(StrEnum):
    HARDWARE_ASSIGN = "HARDWARE_ASSIGN"
    HARDWARE_RETURN = "HARDWARE_RETURN"
    LICENSE_ASSIGN = "LICENSE_ASSIGN"
    LICENSE_REVOKE = "LICENSE_REVOKE"
    MANUAL = "MANUAL"


class Ticket(TimestampMixin, Base):
    __tablename__ = "tickets"
    __table_args__ = (
        Index("ix_tickets_status_priority_sla", "status", "priority", "sla_resolution_due_at"),
        Index("ix_tickets_requester_created", "requester_id", "created_at"),
        Index("ix_tickets_assignee_status", "assignee_id", "status"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    ticket_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(30), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    priority: Mapped[str] = mapped_column(
        String(10), default=TicketPriority.P3.value, nullable=False
    )
    status: Mapped[str] = mapped_column(String(25), default=TicketStatus.OPEN.value, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)

    requester_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    assignee_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    target_user_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    hardware_asset_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("hardware_assets.id", ondelete="SET NULL"), nullable=True
    )
    software_license_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("software_licenses.id", ondelete="SET NULL"), nullable=True
    )
    sla_policy_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("sla_policies.id", ondelete="SET NULL"), nullable=True
    )

    first_responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sla_response_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sla_resolution_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sla_paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sla_paused_total_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    csat_score: Mapped[int | None] = mapped_column(Integer, nullable=True)

    requester = relationship("User", foreign_keys=[requester_id])
    assignee = relationship("User", foreign_keys=[assignee_id])
    target_user = relationship("User", foreign_keys=[target_user_id])
    hardware_asset = relationship("HardwareAsset", foreign_keys=[hardware_asset_id])
    software_license = relationship("SoftwareLicense", foreign_keys=[software_license_id])
    sla_policy = relationship("SlaPolicy", foreign_keys=[sla_policy_id])

    checklists: Mapped[list["TicketChecklist"]] = relationship(
        back_populates="ticket", cascade="all, delete-orphan", order_by="TicketChecklist.sort_order"
    )
    comments: Mapped[list["TicketComment"]] = relationship(
        back_populates="ticket", cascade="all, delete-orphan", order_by="TicketComment.created_at"
    )
    attachments: Mapped[list["Attachment"]] = relationship(
        back_populates="ticket", cascade="all, delete-orphan"
    )


class TicketChecklist(Base):
    __tablename__ = "ticket_checklists"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    item_type: Mapped[str] = mapped_column(
        String(30), default=ChecklistItemType.MANUAL.value, nullable=False
    )
    ref_id: Mapped[int | None] = mapped_column(BigIntType, nullable=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed_by: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    ticket: Mapped[Ticket] = relationship(back_populates="checklists")


class TicketComment(Base):
    __tablename__ = "ticket_comments"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    ticket: Mapped[Ticket] = relationship(back_populates="comments")
    author = relationship("User", foreign_keys=[author_id])


class Attachment(Base):
    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploader_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    ticket: Mapped[Ticket] = relationship(back_populates="attachments")
