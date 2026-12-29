"""Administrator actions: approve providers, approve listings, moderate reviews, manage users."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Accommodation,
    ProviderApproval,
    Review,
    ServiceProvider,
    TourismService,
    TransportService,
    User,
)
from app.services.listings import listing_title

LISTING_MODELS = {
    "accommodation": Accommodation,
    "transport": TransportService,
    "tourism": TourismService,
}
LISTING_LABELS = {
    "accommodation": "Accommodation",
    "transport": "Transportation",
    "tourism": "Tourism service",
}
LISTING_PUBLIC_URLS = {
    "accommodation": "/accommodations",
    "transport": "/transport",
    "tourism": "/tourism-services",
}
USER_ROLES = ("tourist", "provider", "admin")


class AdminActionError(Exception):
    """The admin action is not allowed or the input is not valid."""


class AdminNotFound(Exception):
    """The provider, listing, review or user does not exist."""


# ------------------------------ Provider approvals ---------------------------


def count_providers_by_status(db: Session) -> dict[str, int]:
    counts = {"all": 0, "pending": 0, "approved": 0, "rejected": 0}
    for provider in db.scalars(select(ServiceProvider)):
        counts["all"] += 1
        if provider.approval_status in counts:
            counts[provider.approval_status] += 1
    return counts


def list_providers_for_admin(
    db: Session, status: str | None = None
) -> list[ServiceProvider]:
    query = select(ServiceProvider)
    if status:
        query = query.where(ServiceProvider.approval_status == status)
    return list(
        db.scalars(
            query.order_by(
                ServiceProvider.created_at.desc(), ServiceProvider.id.desc()
            )
        )
    )


def decide_provider(
    db: Session,
    admin: User,
    provider_id: int,
    action: str,
    remarks: str | None = None,
) -> ServiceProvider:
    """Approve or reject a provider profile and write an audit record."""
    if action not in ("approve", "reject"):
        raise AdminActionError("Choose approve or reject.")
    provider = db.get(ServiceProvider, provider_id)
    if provider is None:
        raise AdminNotFound("Provider not found.")

    decision = "approved" if action == "approve" else "rejected"
    provider.approval_status = decision
    provider.approved_at = (
        datetime.now(timezone.utc) if decision == "approved" else None
    )
    db.add(
        ProviderApproval(
            provider_id=provider.id,
            admin_id=admin.id,
            action=decision,
            remarks=remarks,
        )
    )
    db.commit()
    db.refresh(provider)
    return provider


# ------------------------------ Listing approvals ----------------------------


def listing_status_counts(db: Session) -> dict[str, int]:
    counts = {"all": 0, "pending": 0, "approved": 0, "rejected": 0, "draft": 0}
    for model in LISTING_MODELS.values():
        for listing in db.scalars(select(model)):
            counts["all"] += 1
            if listing.status in counts:
                counts[listing.status] += 1
    return counts


def list_listings_for_admin(
    db: Session, listing_type: str = "all", status: str | None = None
) -> list[dict]:
    """Listings of the chosen type(s) and status, newest first, as view rows."""
    types = (
        [listing_type] if listing_type in LISTING_MODELS else list(LISTING_MODELS)
    )
    rows: list[dict] = []
    for type_key in types:
        model = LISTING_MODELS[type_key]
        query = select(model)
        if status:
            query = query.where(model.status == status)
        for listing in db.scalars(query):
            rows.append(
                {
                    "listing_type": type_key,
                    "type_label": LISTING_LABELS[type_key],
                    "id": listing.id,
                    "title": listing_title(listing),
                    "provider_name": listing.provider.business_name,
                    "status": listing.status,
                    "admin_note": listing.admin_note,
                    "created_at": listing.created_at,
                    "reviewed_at": listing.reviewed_at,
                    "public_url": f"{LISTING_PUBLIC_URLS[type_key]}/{listing.id}",
                }
            )
    rows.sort(key=lambda row: row["created_at"], reverse=True)
    return rows


def decide_listing(
    db: Session,
    admin: User,
    listing_type: str,
    listing_id: int,
    action: str,
    note: str | None = None,
) -> object:
    """Approve or reject one listing. A rejection needs a short reason."""
    if action not in ("approve", "reject"):
        raise AdminActionError("Choose approve or reject.")
    model = LISTING_MODELS.get(listing_type)
    if model is None:
        raise AdminNotFound("Listing not found.")
    listing = db.get(model, listing_id)
    if listing is None:
        raise AdminNotFound("Listing not found.")

    if action == "approve":
        listing.status = "approved"
        listing.admin_note = note or None
    else:
        if not note:
            raise AdminActionError("Add a short reason for rejection.")
        listing.status = "rejected"
        listing.admin_note = note

    listing.reviewed_by_id = admin.id
    listing.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(listing)
    return listing


# ------------------------------ Review moderation ----------------------------


def review_status_counts(db: Session) -> dict[str, int]:
    counts = {"all": 0, "published": 0, "hidden": 0}
    for review in db.scalars(select(Review)):
        counts["all"] += 1
        if review.moderation_status in counts:
            counts[review.moderation_status] += 1
    return counts


def list_reviews_for_admin(
    db: Session, status: str | None = None
) -> list[Review]:
    query = select(Review)
    if status:
        query = query.where(Review.moderation_status == status)
    return list(
        db.scalars(query.order_by(Review.created_at.desc(), Review.id.desc()))
    )


def moderate_review(db: Session, review_id: int, action: str) -> Review:
    """Hide a review from public pages, or publish it again."""
    if action not in ("hide", "publish"):
        raise AdminActionError("Choose hide or publish.")
    review = db.get(Review, review_id)
    if review is None:
        raise AdminNotFound("Review not found.")
    review.moderation_status = "hidden" if action == "hide" else "published"
    db.commit()
    db.refresh(review)
    return review


# ------------------------------- User management -----------------------------


def list_users_for_admin(
    db: Session, role: str | None = None, q: str | None = None
) -> list[User]:
    query = select(User)
    if role in USER_ROLES:
        query = query.where(User.role == role)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        query = query.where(
            User.full_name.ilike(pattern) | User.email.ilike(pattern)
        )
    return list(db.scalars(query.order_by(User.created_at.desc(), User.id.desc())))


def toggle_user_active(db: Session, admin: User, user_id: int) -> User:
    """Activate or deactivate an account. An admin cannot lock themselves out."""
    user = db.get(User, user_id)
    if user is None:
        raise AdminNotFound("User not found.")
    if user.id == admin.id:
        raise AdminActionError("You cannot deactivate your own account.")
    user.is_active = not user.is_active
    db.commit()
    db.refresh(user)
    return user
