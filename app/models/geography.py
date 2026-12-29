from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.accommodation import Accommodation
    from app.models.provider import ServiceProvider


class Province(Base):
    """Top-level administrative area. All seven provinces of Nepal are stored."""

    __tablename__ = "provinces"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)

    districts: Mapped[list[District]] = relationship(back_populates="province")


class District(Base):
    """District inside a province. Koshi Province has 14 districts."""

    __tablename__ = "districts"
    __table_args__ = (
        UniqueConstraint("province_id", "name", name="uq_districts_province_name"),
        Index("ix_districts_province_id", "province_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    province_id: Mapped[int] = mapped_column(
        ForeignKey("provinces.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)

    province: Mapped[Province] = relationship(back_populates="districts")
    municipalities: Mapped[list[Municipality]] = relationship(
        back_populates="district"
    )
    destinations: Mapped[list[Destination]] = relationship(back_populates="district")


class Municipality(Base):
    """Local level: metropolitan city, sub-metropolitan city, municipality or rural municipality."""

    __tablename__ = "municipalities"
    __table_args__ = (
        UniqueConstraint("district_id", "name", name="uq_municipalities_district_name"),
        Index("ix_municipalities_district_id", "district_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    district_id: Mapped[int] = mapped_column(
        ForeignKey("districts.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    # Example values: "Metropolitan City", "Municipality", "Rural Municipality".
    type: Mapped[str | None] = mapped_column(String(40))

    district: Mapped[District] = relationship(back_populates="municipalities")


class Destination(Base, TimestampMixin):
    """Tourist place shown on the homepage and used in search."""

    __tablename__ = "destinations"
    __table_args__ = (Index("ix_destinations_district_id", "district_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    district_id: Mapped[int] = mapped_column(
        ForeignKey("districts.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(140), unique=True, index=True, nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text)
    image_path: Mapped[str | None] = mapped_column(String(255))
    is_featured: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    district: Mapped[District] = relationship(back_populates="destinations")
    # Listings close to this destination. No cascade: a destination is only
    # deleted by an admin after affected listings are updated.
    accommodations: Mapped[list[Accommodation]] = relationship(
        back_populates="destination"
    )
