from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Review, User
from app.services.listings import get_approved_listing

LISTING_COLUMNS = {
    "accommodation": "accommodation_id",
    "transport": "transport_service_id",
    "tourism": "tourism_service_id",
}


class ReviewError(Exception):
    """The review cannot be saved, for example a duplicate review."""


class ReviewListingNotFound(Exception):
    """The listing does not exist or is not approved."""


def get_user_review(
    db: Session, tourist_id: int, listing_type: str, listing_id: int
) -> Review | None:
    column = getattr(Review, LISTING_COLUMNS[listing_type])
    return db.scalar(
        select(Review).where(
            Review.tourist_id == tourist_id,
            column == listing_id,
        )
    )


def create_review(
    db: Session,
    tourist: User,
    listing_type: str,
    listing_id: int,
    rating: int,
    comment: str | None = None,
) -> Review:
    """Create a review for one approved listing.

    A tourist can review the same listing only once. The unique index in the
    database also protects this rule when two requests arrive together.
    """
    listing = get_approved_listing(db, listing_type, listing_id)
    if listing is None:
        raise ReviewListingNotFound("Listing not found.")

    if get_user_review(db, tourist.id, listing_type, listing.id) is not None:
        raise ReviewError("You have already reviewed this listing.")

    column = LISTING_COLUMNS[listing_type]
    review = Review(
        tourist_id=tourist.id,
        provider_id=listing.provider_id,
        rating=rating,
        comment=comment,
        moderation_status="published",
        **{column: listing.id},
    )
    db.add(review)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ReviewError("You have already reviewed this listing.")
    db.refresh(review)
    return review
