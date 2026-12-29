from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.provider import ServiceProvider


class ServiceCategory(Base):
    """Service category in two levels, managed by the administrator.

    Level 0 (parent_id is NULL) is a group: Accommodation, Transportation,
    Tourism services. Level 1 categories are the specific types, for example
    Local homestay or Tourist bus.
    """

    __tablename__ = "service_categories"
    __table_args__ = (
        CheckConstraint(
            "group_name IN ('accommodation', 'transport', 'tourism')",
            name="ck_service_categories_group",
        ),
        Index("ix_service_categories_parent_id", "parent_id"),
        Index("ix_service_categories_group", "group_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(100), unique=True, index=True, nullable=False
    )
    # "group" is a reserved SQL word, so the column is called group_name.
    group_name: Mapped[str] = mapped_column(String(20), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("service_categories.id", ondelete="CASCADE")
    )
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    parent: Mapped[ServiceCategory | None] = relationship(
        back_populates="children", remote_side="ServiceCategory.id"
    )
    children: Mapped[list[ServiceCategory]] = relationship(back_populates="parent")
    providers: Mapped[list[ServiceProvider]] = relationship(back_populates="category")
