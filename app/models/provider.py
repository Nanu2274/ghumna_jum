from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.accommodation import Accommodation
    from app.models.category import ServiceCategory
    from app.models.geography import District, Municipality, Province
    from app.models.tourism import TourismService
    from app.models.transport import TransportService
    from app.models.user import User


class ServiceProvider(Base, TimestampMixin):
    """Business profile owned by a provider user. Needs admin approval."""

    __tablename__ = "service_providers"
    __table_args__ = (
        CheckConstraint(
            "approval_status IN ('pending', 'approved', 'rejected')",
            name="ck_service_providers_approval_status",
        ),
        Index("ix_service_providers_approval_status", "approval_status"),
        Index("ix_service_providers_district_id", "district_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # One user account owns at most one provider profile.
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    business_name: Mapped[str] = mapped_column(String(150), nullable=False)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("service_categories.id", ondelete="RESTRICT"), nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text)
    contact_email: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    address: Mapped[str | None] = mapped_column(String(255))
    province_id: Mapped[int] = mapped_column(
        ForeignKey("provinces.id", ondelete="RESTRICT"), nullable=False
    )
    district_id: Mapped[int] = mapped_column(
        ForeignKey("districts.id", ondelete="RESTRICT"), nullable=False
    )
    municipality_id: Mapped[int | None] = mapped_column(
        ForeignKey("municipalities.id", ondelete="SET NULL")
    )
    approval_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", server_default="pending"
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(back_populates="provider")
    category: Mapped[ServiceCategory] = relationship(back_populates="providers")
    province: Mapped[Province] = relationship()
    district: Mapped[District] = relationship()
    municipality: Mapped[Municipality | None] = relationship()

    # Deleting a provider removes its listings, approvals and their child rows.
    approvals: Mapped[list[ProviderApproval]] = relationship(
        back_populates="provider",
        order_by="ProviderApproval.created_at.desc()",
        cascade="all, delete-orphan",
    )
    accommodations: Mapped[list[Accommodation]] = relationship(
        back_populates="provider", cascade="all, delete-orphan"
    )
    transport_services: Mapped[list[TransportService]] = relationship(
        back_populates="provider", cascade="all, delete-orphan"
    )
    tourism_services: Mapped[list[TourismService]] = relationship(
        back_populates="provider", cascade="all, delete-orphan"
    )


class ProviderApproval(Base):
    """Audit record of each admin decision on a provider profile."""

    __tablename__ = "provider_approvals"
    __table_args__ = (
        CheckConstraint(
            "action IN ('approved', 'rejected')", name="ck_provider_approvals_action"
        ),
        Index("ix_provider_approvals_provider_id", "provider_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(
        ForeignKey("service_providers.id", ondelete="CASCADE"), nullable=False
    )
    admin_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    action: Mapped[str] = mapped_column(String(10), nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    provider: Mapped[ServiceProvider] = relationship(back_populates="approvals")
    admin: Mapped[User] = relationship(back_populates="approvals")
