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
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.category import ServiceCategory
    from app.models.geography import Destination, District, Municipality
    from app.models.provider import ServiceProvider
    from app.models.user import User


class Accommodation(Base, TimestampMixin):
    """Hotels, resorts, guesthouses and homestays share this table.

    Homestays have a few extra optional columns (host_name, room_capacity,
    meals_available, cultural_activities). This lets them use the same search,
    images, reviews and enquiry features as other accommodation.
    """

    __tablename__ = "accommodations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'pending', 'approved', 'rejected')",
            name="ck_accommodations_status",
        ),
        CheckConstraint(
            "price_min IS NULL OR price_min >= 0", name="ck_accommodations_price_min"
        ),
        CheckConstraint(
            "price_max IS NULL OR price_max >= 0", name="ck_accommodations_price_max"
        ),
        CheckConstraint(
            "price_min IS NULL OR price_max IS NULL OR price_max >= price_min",
            name="ck_accommodations_price_range",
        ),
        CheckConstraint(
            "room_capacity IS NULL OR room_capacity > 0",
            name="ck_accommodations_room_capacity",
        ),
        # Index for the most common search: approved listings in a district,
        # optionally filtered by accommodation type.
        Index("ix_accommodations_search", "status", "district_id", "category_id"),
        Index("ix_accommodations_price_min", "price_min"),
        Index("ix_accommodations_destination_id", "destination_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(
        ForeignKey("service_providers.id", ondelete="CASCADE"), nullable=False
    )
    # Sub-category such as "Three-star hotel" or "Local homestay".
    category_id: Mapped[int] = mapped_column(
        ForeignKey("service_categories.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(String(255))
    district_id: Mapped[int] = mapped_column(
        ForeignKey("districts.id", ondelete="RESTRICT"), nullable=False
    )
    municipality_id: Mapped[int | None] = mapped_column(
        ForeignKey("municipalities.id", ondelete="SET NULL")
    )
    destination_id: Mapped[int | None] = mapped_column(
        ForeignKey("destinations.id", ondelete="SET NULL")
    )
    # Indicative price per night in Nepali Rupees (NPR).
    price_min: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    price_max: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    # Free text written by the provider. There is no live availability system.
    availability_note: Mapped[str | None] = mapped_column(Text)

    # Optional fields used mostly by homestays.
    host_name: Mapped[str | None] = mapped_column(String(120))
    room_capacity: Mapped[int | None] = mapped_column(Integer)
    meals_available: Mapped[str | None] = mapped_column(Text)
    cultural_activities: Mapped[str | None] = mapped_column(Text)

    # Listing approval: draft -> pending -> approved or rejected.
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

    provider: Mapped[ServiceProvider] = relationship(back_populates="accommodations")
    category: Mapped[ServiceCategory] = relationship()
    district: Mapped[District] = relationship()
    municipality: Mapped[Municipality | None] = relationship()
    destination: Mapped[Destination | None] = relationship(
        back_populates="accommodations"
    )
    reviewed_by: Mapped[User | None] = relationship()
    rooms: Mapped[list[AccommodationRoom]] = relationship(
        back_populates="accommodation",
        cascade="all, delete-orphan",
        order_by="AccommodationRoom.price_per_night",
    )
    facilities: Mapped[list[AccommodationFacility]] = relationship(
        back_populates="accommodation",
        cascade="all, delete-orphan",
        order_by="AccommodationFacility.name",
    )


class AccommodationRoom(Base):
    """Room type with an indicative price for that room."""

    __tablename__ = "accommodation_rooms"
    __table_args__ = (
        CheckConstraint(
            "capacity IS NOT NULL AND capacity > 0", name="ck_accommodation_rooms_capacity"
        ),
        CheckConstraint(
            "price_per_night >= 0", name="ck_accommodation_rooms_price"
        ),
        UniqueConstraint(
            "accommodation_id", "room_type", name="uq_accommodation_rooms_type"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    accommodation_id: Mapped[int] = mapped_column(
        ForeignKey("accommodations.id", ondelete="CASCADE"), nullable=False
    )
    room_type: Mapped[str] = mapped_column(String(100), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    price_per_night: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    accommodation: Mapped[Accommodation] = relationship(back_populates="rooms")


class AccommodationFacility(Base):
    """Facility name for an accommodation, for example "Wi-Fi" or "Hot water"."""

    __tablename__ = "accommodation_facilities"
    __table_args__ = (
        UniqueConstraint(
            "accommodation_id", "name", name="uq_accommodation_facilities_name"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    accommodation_id: Mapped[int] = mapped_column(
        ForeignKey("accommodations.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)

    accommodation: Mapped[Accommodation] = relationship(back_populates="facilities")
