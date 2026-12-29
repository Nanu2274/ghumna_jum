from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.accommodation import Accommodation
    from app.models.tourism import TourismService
    from app.models.transport import TransportService
    from app.models.user import User


class Favourite(Base):
    """A listing saved by a tourist. One save per tourist per listing."""

    __tablename__ = "favourites"
    __table_args__ = (
        CheckConstraint(
            "(accommodation_id IS NOT NULL)::int"
            " + (transport_service_id IS NOT NULL)::int"
            " + (tourism_service_id IS NOT NULL)::int = 1",
            name="ck_favourites_one_listing",
        ),
        UniqueConstraint(
            "tourist_id", "accommodation_id", name="uq_favourites_tourist_accommodation"
        ),
        UniqueConstraint(
            "tourist_id", "transport_service_id", name="uq_favourites_tourist_transport"
        ),
        UniqueConstraint(
            "tourist_id", "tourism_service_id", name="uq_favourites_tourist_tourism"
        ),
        Index("ix_favourites_tourist_id", "tourist_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tourist_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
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
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    tourist: Mapped[User] = relationship()
    accommodation: Mapped[Accommodation | None] = relationship()
    transport_service: Mapped[TransportService | None] = relationship()
    tourism_service: Mapped[TourismService | None] = relationship()
