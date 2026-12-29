from __future__ import annotations

from datetime import datetime, time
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
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.category import ServiceCategory
    from app.models.geography import District
    from app.models.provider import ServiceProvider
    from app.models.user import User


class TransportService(Base, TimestampMixin):
    """Local transport listing: bus, taxi, jeep, rental, airport pickup and so on."""

    __tablename__ = "transport_services"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'pending', 'approved', 'rejected')",
            name="ck_transport_services_status",
        ),
        CheckConstraint(
            "capacity IS NULL OR capacity > 0", name="ck_transport_services_capacity"
        ),
        CheckConstraint(
            "price_min IS NULL OR price_min >= 0",
            name="ck_transport_services_price_min",
        ),
        CheckConstraint(
            "price_max IS NULL OR price_max >= 0",
            name="ck_transport_services_price_max",
        ),
        CheckConstraint(
            "price_min IS NULL OR price_max IS NULL OR price_max >= price_min",
            name="ck_transport_services_price_range",
        ),
        Index("ix_transport_services_search", "status", "category_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(
        ForeignKey("service_providers.id", ondelete="CASCADE"), nullable=False
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("service_categories.id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    # Example: "Toyota Hiace", "Mahindra Scorpio", "Suzuki Swift".
    vehicle_type: Mapped[str | None] = mapped_column(String(100))
    capacity: Mapped[int | None] = mapped_column(Integer)
    # Indicative fare in Nepali Rupees (NPR).
    price_min: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    price_max: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    # Example: "per trip", "per seat", "per day".
    price_note: Mapped[str | None] = mapped_column(String(60))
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

    provider: Mapped[ServiceProvider] = relationship(back_populates="transport_services")
    category: Mapped[ServiceCategory] = relationship()
    reviewed_by: Mapped[User | None] = relationship()
    routes: Mapped[list[TransportRoute]] = relationship(
        back_populates="transport_service",
        cascade="all, delete-orphan",
        order_by="TransportRoute.origin_name",
    )


class TransportRoute(Base):
    """A route served by a transport listing.

    Origin and destination names are free text, so stops like "Biratnagar
    Airport" work. District links are optional and help search by district.
    """

    __tablename__ = "transport_routes"
    __table_args__ = (
        CheckConstraint(
            "estimated_fare IS NULL OR estimated_fare >= 0",
            name="ck_transport_routes_fare",
        ),
        Index("ix_transport_routes_origin_district", "origin_district_id"),
        Index("ix_transport_routes_destination_district", "destination_district_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    transport_service_id: Mapped[int] = mapped_column(
        ForeignKey("transport_services.id", ondelete="CASCADE"), nullable=False
    )
    origin_name: Mapped[str] = mapped_column(String(120), nullable=False)
    origin_district_id: Mapped[int | None] = mapped_column(
        ForeignKey("districts.id", ondelete="SET NULL")
    )
    destination_name: Mapped[str] = mapped_column(String(120), nullable=False)
    destination_district_id: Mapped[int | None] = mapped_column(
        ForeignKey("districts.id", ondelete="SET NULL")
    )
    departure_time: Mapped[time | None] = mapped_column(Time)
    estimated_fare: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    # Approximate travel time in hours.
    duration_hours: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))

    transport_service: Mapped[TransportService] = relationship(back_populates="routes")
    origin_district: Mapped[District | None] = relationship(
        foreign_keys=[origin_district_id]
    )
    destination_district: Mapped[District | None] = relationship(
        foreign_keys=[destination_district_id]
    )
