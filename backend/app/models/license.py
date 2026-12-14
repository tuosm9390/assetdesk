from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, BigIntType, TimestampMixin, utcnow


class LicenseType(StrEnum):
    SEAT_BASED = "SEAT_BASED"
    SITE_WIDE = "SITE_WIDE"


class BillingCycle(StrEnum):
    MONTHLY = "MONTHLY"
    ANNUAL = "ANNUAL"


class LicenseStatus(StrEnum):
    ACTIVE = "ACTIVE"
    EXPIRING = "EXPIRING"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class SoftwareLicense(TimestampMixin, Base):
    __tablename__ = "software_licenses"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    vendor: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    plan_name: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    license_type: Mapped[str] = mapped_column(
        String(20), default=LicenseType.SEAT_BASED.value, nullable=False
    )
    total_seats: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    cost_per_seat: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    billing_cycle: Mapped[str] = mapped_column(
        String(20), default=BillingCycle.ANNUAL.value, nullable=False
    )
    renewal_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    status: Mapped[str] = mapped_column(
        String(20), default=LicenseStatus.ACTIVE.value, nullable=False
    )
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    assignments: Mapped[list["LicenseAssignment"]] = relationship(
        back_populates="license", cascade="all, delete-orphan"
    )


class LicenseAssignment(Base):
    __tablename__ = "license_assignments"
    __table_args__ = (
        Index(
            "uq_active_license_assignment",
            "license_id",
            "user_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
            sqlite_where=text("revoked_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    license_id: Mapped[int] = mapped_column(
        BigIntType,
        ForeignKey("software_licenses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    assigned_by: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str] = mapped_column(String(500), default="", nullable=False)

    license: Mapped[SoftwareLicense] = relationship(back_populates="assignments")
    user = relationship("User", foreign_keys=[user_id])
    assigner = relationship("User", foreign_keys=[assigned_by])
