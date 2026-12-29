from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Enquiry, ServiceProvider, User
from app.services.listings import get_approved_listing

LISTING_COLUMNS = {
    "accommodation": "accommodation_id",
    "transport": "transport_service_id",
    "tourism": "tourism_service_id",
}


class EnquiryError(Exception):
    """The enquiry data is not valid."""


class EnquiryNotFound(Exception):
    """The listing or enquiry does not exist, or does not belong to the provider."""


def create_enquiry(
    db: Session,
    tourist: User,
    listing_type: str,
    listing_id: int,
    message: str,
    preferred_date: date | None = None,
    number_of_people: int | None = None,
) -> Enquiry:
    """Create a pending enquiry for one approved listing.

    The provider is taken from the listing on the server, so a visitor cannot
    send an enquiry to a provider of their choice directly.
    """
    listing = get_approved_listing(db, listing_type, listing_id)
    if listing is None:
        raise EnquiryNotFound("Listing not found.")
    column = LISTING_COLUMNS[listing_type]

    enquiry = Enquiry(
        tourist_id=tourist.id,
        provider_id=listing.provider_id,
        message=message,
        preferred_date=preferred_date,
        number_of_people=number_of_people,
        status="pending",
        **{column: listing.id},
    )
    db.add(enquiry)
    db.commit()
    db.refresh(enquiry)
    return enquiry


def list_tourist_enquiries(db: Session, tourist_id: int) -> list[Enquiry]:
    """All enquiries sent by one tourist, newest first."""
    return list(
        db.scalars(
            select(Enquiry)
            .where(Enquiry.tourist_id == tourist_id)
            .order_by(Enquiry.created_at.desc(), Enquiry.id.desc())
        )
    )


def list_provider_enquiries(
    db: Session, provider_id: int, status: str | None = None
) -> list[Enquiry]:
    """Enquiries received by one provider, newest first, optionally by status."""
    query = select(Enquiry).where(Enquiry.provider_id == provider_id)
    if status:
        query = query.where(Enquiry.status == status)
    return list(
        db.scalars(query.order_by(Enquiry.created_at.desc(), Enquiry.id.desc()))
    )


def count_provider_enquiries_by_status(db: Session, provider_id: int) -> dict[str, int]:
    """Status counts for the filter links on the provider enquiry page."""
    counts = {"all": 0, "pending": 0, "responded": 0, "accepted": 0, "rejected": 0, "closed": 0}
    for enquiry in db.scalars(select(Enquiry).where(Enquiry.provider_id == provider_id)):
        counts["all"] += 1
        if enquiry.status in counts:
            counts[enquiry.status] += 1
    return counts


def get_provider_enquiry(db: Session, provider_id: int, enquiry_id: int) -> Enquiry:
    enquiry = db.scalar(
        select(Enquiry).where(
            Enquiry.id == enquiry_id, Enquiry.provider_id == provider_id
        )
    )
    if enquiry is None:
        raise EnquiryNotFound("Enquiry not found.")
    return enquiry


def reply_to_enquiry(
    db: Session,
    provider_id: int,
    enquiry_id: int,
    response: str,
    status: str,
) -> Enquiry:
    """Save the provider's reply and update the enquiry status."""
    enquiry = get_provider_enquiry(db, provider_id, enquiry_id)
    enquiry.provider_response = response
    enquiry.status = status
    enquiry.responded_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(enquiry)
    return enquiry


def provider_for_user(db: Session, user_id: int) -> ServiceProvider | None:
    return db.scalar(select(ServiceProvider).where(ServiceProvider.user_id == user_id))
