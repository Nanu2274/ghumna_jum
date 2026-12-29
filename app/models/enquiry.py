from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.accommodation import Accommodation
    from app.models.provider import ServiceProvider
    from app.models.tourism import TourismService
    from app.models.transport import TransportService
    from app.models.user import User


class Enquiry(Base, TimestampMixin):
    """Message from a tourist to a provider about one listing.

    provider_id is stored next to the listing link. It can be worked out from
    the listing, but keeping it makes the provider inbox query simple.
    """

    __tablename__ = "enquiries"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'responded', 'accepted', 'rejected', 'closed')",
            name="ck_enquiries_status",
        ),
        CheckConstraint(
            "number_of_people IS NULL OR number_of_people > 0",
            name="ck_enquiries_number_of_people",
        ),
        CheckConstraint(
            "(accommodation_id IS NOT NULL)::int"
            " + (transport_service_id IS NOT NULL)::int"
            " + (tourism_service_id IS NOT NULL)::int = 1",
            name="ck_enquiries_one_listing",
        ),
        Index("ix_enquiries_provider_status", "provider_id", "status"),
        Index("ix_enquiries_tourist_id", "tourist_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tourist_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    provider_id: Mapped[int] = mapped_column(
        ForeignKey("service_providers.id", ondelete="CASCADE"), nullable=False
    )
    accommodation_id: Mapped[int | None] = mapped_column(
        ForeignKey("accommodations.id", ondelete="CASCADE")
    )
    transport_service_id: Mapped[int | None] = mapped_column(
        ForeignKey("transport_services.id", ondelete="CASCADE")
    )
    tourism_service_id: Mapped[int | None] = mapped_column(
        ForeignKey("tourism_services.id", ondelete="CASCADE")
    )
    preferred_date: Mapped[date | None] = mapped_column(Date)
    number_of_people: Mapped[int | None] = mapped_column(Integer)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", server_default="pending"
    )
    provider_response: Mapped[str | None] = mapped_column(Text)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    tourist: Mapped[User] = relationship()
    provider: Mapped[ServiceProvider] = relationship()
    accommodation: Mapped[Accommodation | None] = relationship()
    transport_service: Mapped[TransportService | None] = relationship()
    tourism_service: Mapped[TourismService | None] = relationship()
