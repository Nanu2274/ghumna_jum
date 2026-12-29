from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.accommodation import Accommodation
    from app.models.tourism import TourismService
    from app.models.transport import TransportService


class ServiceImage(Base):
    """A picture for one listing of any type.

    Exactly one of the three listing columns must be filled. The CHECK
    constraint enforces this, and each column is a real foreign key.
    """

    __tablename__ = "service_images"
    __table_args__ = (
        CheckConstraint(
            "(accommodation_id IS NOT NULL)::int"
            " + (transport_service_id IS NOT NULL)::int"
            " + (tourism_service_id IS NOT NULL)::int = 1",
            name="ck_service_images_one_listing",
        ),
        Index("ix_service_images_accommodation_id", "accommodation_id"),
        Index("ix_service_images_transport_service_id", "transport_service_id"),
        Index("ix_service_images_tourism_service_id", "tourism_service_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    accommodation_id: Mapped[int | None] = mapped_column(
        ForeignKey("accommodations.id", ondelete="CASCADE")
    )
    transport_service_id: Mapped[int | None] = mapped_column(
        ForeignKey("transport_services.id", ondelete="CASCADE")
    )
    tourism_service_id: Mapped[int | None] = mapped_column(
        ForeignKey("tourism_services.id", ondelete="CASCADE")
    )
    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    file_path: Mapped[str] = mapped_column(String(255), nullable=False)
    caption: Mapped[str | None] = mapped_column(String(200))
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    accommodation: Mapped[Accommodation | None] = relationship()
    transport_service: Mapped[TransportService | None] = relationship()
    tourism_service: Mapped[TourismService | None] = relationship()
