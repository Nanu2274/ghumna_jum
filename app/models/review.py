from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.accommodation import Accommodation
    from app.models.provider import ServiceProvider
    from app.models.tourism import TourismService
    from app.models.transport import TransportService
    from app.models.user import User


class Review(Base):
    """Customer rating and feedback for one listing.

    The three partial unique indexes stop the same tourist from reviewing the
    same listing twice. Hidden reviews stay in the table for moderation.
    """

    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating"),
        CheckConstraint(
            "moderation_status IN ('published', 'hidden')",
            name="ck_reviews_moderation_status",
        ),
        CheckConstraint(
            "(accommodation_id IS NOT NULL)::int"
            " + (transport_service_id IS NOT NULL)::int"
            " + (tourism_service_id IS NOT NULL)::int = 1",
            name="ck_reviews_one_listing",
        ),
        Index("ix_reviews_provider_id", "provider_id"),
        Index("ix_reviews_accommodation_id", "accommodation_id"),
        Index("ix_reviews_transport_service_id", "transport_service_id"),
        Index("ix_reviews_tourism_service_id", "tourism_service_id"),
        Index(
            "uq_reviews_tourist_accommodation",
            "tourist_id",
            "accommodation_id",
            unique=True,
            postgresql_where=text("accommodation_id IS NOT NULL"),
        ),
        Index(
            "uq_reviews_tourist_transport",
            "tourist_id",
            "transport_service_id",
            unique=True,
            postgresql_where=text("transport_service_id IS NOT NULL"),
        ),
        Index(
            "uq_reviews_tourist_tourism",
            "tourist_id",
            "tourism_service_id",
            unique=True,
            postgresql_where=text("tourism_service_id IS NOT NULL"),
        ),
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
    rating: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    moderation_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="published", server_default="published"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    tourist: Mapped[User] = relationship()
    provider: Mapped[ServiceProvider] = relationship()
    accommodation: Mapped[Accommodation | None] = relationship()
    transport_service: Mapped[TransportService | None] = relationship()
    tourism_service: Mapped[TourismService | None] = relationship()
