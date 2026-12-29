from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Accommodation,
    Favourite,
    TourismService,
    TransportService,
)
from app.services.listings import get_approved_listing
from app.services.search import accommodation_cards, tourism_cards, transport_cards

LISTING_COLUMNS = {
    "accommodation": "accommodation_id",
    "transport": "transport_service_id",
    "tourism": "tourism_service_id",
}


class FavouriteNotFound(Exception):
    """The listing does not exist or is not approved."""


def is_favourite(
    db: Session, tourist_id: int, listing_type: str, listing_id: int
) -> bool:
    column = getattr(Favourite, LISTING_COLUMNS[listing_type])
    favourite = db.scalar(
        select(Favourite).where(
            Favourite.tourist_id == tourist_id,
            column == listing_id,
        )
    )
    return favourite is not None


def toggle_favourite(
    db: Session, tourist_id: int, listing_type: str, listing_id: int
) -> bool:
    """Save the listing when it is not saved, or remove it when it is saved.

    Returns True when the listing is saved after the change.
    """
    listing = get_approved_listing(db, listing_type, listing_id)
    if listing is None:
        raise FavouriteNotFound("Listing not found.")

    column_name = LISTING_COLUMNS[listing_type]
    column = getattr(Favourite, column_name)
    favourite = db.scalar(
        select(Favourite).where(Favourite.tourist_id == tourist_id, column == listing.id)
    )
    if favourite is not None:
        db.delete(favourite)
        db.commit()
        return False

    db.add(Favourite(tourist_id=tourist_id, **{column_name: listing.id}))
    db.commit()
    return True


def list_favourite_cards(db: Session, tourist_id: int) -> list[dict]:
    """Saved listings as card dictionaries, newest saved first.

    Listings that are no longer approved (for example, after an edit) are
    left out of the public list.
    """
    favourites = list(
        db.scalars(
            select(Favourite)
            .where(Favourite.tourist_id == tourist_id)
            .order_by(Favourite.created_at.desc(), Favourite.id.desc())
        )
    )
    if not favourites:
        return []

    accommodation_ids = [f.accommodation_id for f in favourites if f.accommodation_id]
    transport_ids = [f.transport_service_id for f in favourites if f.transport_service_id]
    tourism_ids = [f.tourism_service_id for f in favourites if f.tourism_service_id]

    def approved(model, ids):
        if not ids:
            return []
        return list(
            db.scalars(
                select(model).where(model.id.in_(ids), model.status == "approved")
            )
        )

    accommodations = approved(Accommodation, accommodation_ids)
    transport_services = approved(TransportService, transport_ids)
    tourism_services = approved(TourismService, tourism_ids)

    accommodation_map = {
        item.id: card
        for item, card in zip(accommodations, accommodation_cards(db, accommodations))
    }
    transport_map = {
        item.id: card
        for item, card in zip(transport_services, transport_cards(db, transport_services))
    }
    tourism_map = {
        item.id: card
        for item, card in zip(tourism_services, tourism_cards(db, tourism_services))
    }

    result: list[dict] = []
    for favourite in favourites:
        if favourite.accommodation_id and favourite.accommodation_id in accommodation_map:
            result.append(
                {
                    "listing_type": "accommodation",
                    "listing_id": favourite.accommodation_id,
                    "card": accommodation_map[favourite.accommodation_id],
                }
            )
        elif favourite.transport_service_id and favourite.transport_service_id in transport_map:
            result.append(
                {
                    "listing_type": "transport",
                    "listing_id": favourite.transport_service_id,
                    "card": transport_map[favourite.transport_service_id],
                }
            )
        elif favourite.tourism_service_id and favourite.tourism_service_id in tourism_map:
            result.append(
                {
                    "listing_type": "tourism",
                    "listing_id": favourite.tourism_service_id,
                    "card": tourism_map[favourite.tourism_service_id],
                }
            )
    return result
