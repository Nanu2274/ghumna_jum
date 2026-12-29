from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.category import ServiceCategory
    from app.models.provider import ServiceProvider
    from app.models.user import User


class TourismService(Base, TimestampMixin):
    """Other tourism services: tour guides, trekking guides, travel agencies, restaurants."""

    __tablename__ = "tourism_services"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'pending', 'approved', 'rejected')",
            name="ck_tourism_services_status",
        ),
        CheckConstraint(
            "price IS NULL OR price >= 0", name="ck_tourism_services_price"
        ),
        Index("ix_tourism_services_search", "status", "category_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(
        ForeignKey("service_providers.id", ondelete="CASCADE"), nullable=False
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("service_categories.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    # Indicative price in Nepali Rupees (NPR).
    price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    # Example: "per day", "per person", "per trip".
    price_unit: Mapped[str | None] = mapped_column(String(60))
    service_area: Mapped[str | None] = mapped_column(String(255))
    availability_note: Mapped[str | None] = mapped_column(Text)

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="draft", server_default="draft"
    )
    admin_note: Mapped[str | None] = mapped_column(Text)
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_featured: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    provider: Mapped[ServiceProvider] = relationship(back_populates="tourism_services")
    category: Mapped[ServiceCategory] = relationship()
    reviewed_by: Mapped[User | None] = relationship()
