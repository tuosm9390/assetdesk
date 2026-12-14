from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, BigIntType, TimestampMixin, utcnow


class AssetCategory(StrEnum):
    LAPTOP = "LAPTOP"
    MONITOR = "MONITOR"
    PERIPHERAL = "PERIPHERAL"
    MOBILE = "MOBILE"


class AssetStatus(StrEnum):
    IN_STOCK = "IN_STOCK"
    ASSIGNED = "ASSIGNED"
    IN_REPAIR = "IN_REPAIR"
    LOST = "LOST"
    RETIRED = "RETIRED"


class ReturnCondition(StrEnum):
    GOOD = "GOOD"
    DAMAGED = "DAMAGED"
    LOST = "LOST"


class HardwareAsset(TimestampMixin, Base):
    __tablename__ = "hardware_assets"
    __table_args__ = (Index("ix_hardware_assets_status_category", "status", "category"),)

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    asset_tag: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    serial_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    manufacturer: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=AssetStatus.IN_STOCK.value, nullable=False
    )
    current_user_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    purchased_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    warranty_expires_at: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    purchase_price: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    location: Mapped[str] = mapped_column(String(120), default="본사 IT 창고", nullable=False)

    current_user = relationship("User", foreign_keys=[current_user_id])
    assignments: Mapped[list["AssetAssignment"]] = relationship(
        back_populates="asset", cascade="all, delete-orphan"
    )


class AssetAssignment(Base):
    __tablename__ = "asset_assignments"
    __table_args__ = (
        Index(
            "uq_active_asset_assignment",
            "asset_id",
            unique=True,
            postgresql_where=text("returned_at IS NULL"),
            sqlite_where=text("returned_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    asset_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("hardware_assets.id", ondelete="CASCADE"), nullable=False, index=True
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
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    return_condition: Mapped[str | None] = mapped_column(String(20), nullable=True)
    note: Mapped[str] = mapped_column(String(500), default="", nullable=False)

    asset: Mapped[HardwareAsset] = relationship(back_populates="assignments")
    user = relationship("User", foreign_keys=[user_id])
    assigner = relationship("User", foreign_keys=[assigned_by])
