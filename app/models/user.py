from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.provider import ProviderApproval, ServiceProvider


class User(Base, TimestampMixin):
    """Every person who logs in: tourist, provider owner or admin."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('tourist', 'provider', 'admin')", name="ck_users_role"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        String(20), nullable=False, default="tourist", server_default="tourist"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    profile: Mapped[UserProfile | None] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    # Deleting a provider user also removes the business profile and listings.
    provider: Mapped[ServiceProvider | None] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    # Approvals performed by this user when the user is an administrator.
    approvals: Mapped[list[ProviderApproval]] = relationship(back_populates="admin")


class UserProfile(Base, TimestampMixin):
    """Extra personal details, kept in a separate table from login data."""

    __tablename__ = "user_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    phone: Mapped[str | None] = mapped_column(String(30))
    address: Mapped[str | None] = mapped_column(String(255))
    avatar_path: Mapped[str | None] = mapped_column(String(255))
    bio: Mapped[str | None] = mapped_column(Text)

    user: Mapped[User] = relationship(back_populates="profile")
