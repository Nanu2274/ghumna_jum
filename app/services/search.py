"""Public search and catalogue queries.

All filters run in the database with SQL. Only approved listings are shown.
Average ratings are calculated from published reviews in the reviews table.
"""

import math
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Accommodation,
    AccommodationFacility,
    Destination,
    District,
    Review,
    ServiceCategory,
    ServiceImage,
    ServiceProvider,
    TourismService,
    TransportRoute,
    TransportService,
)

HOMESTAY_SLUGS = ("local-homestay", "community-homestay")
HOTEL_SLUGS = (
    "five-star-hotel",
    "four-star-hotel",
    "three-star-hotel",
    "other-hotel",
    "budget-hotel",
    "resort",
    "boutique-hotel",
)
TOURISM_GROUP = "tourism"
ACCOMMODATION_GROUP = "accommodation"
TRANSPORT_GROUP = "transport"

LISTING_ID_COLUMNS = {
    "accommodation": "accommodation_id",
    "transport": "transport_service_id",
    "tourism": "tourism_service_id",
}


@dataclass
class PageResult:
    """One page of search results."""

    items: list
    total: int
    page: int
    per_page: int
    total_pages: int


def like_pattern(text: str) -> str:
    """Turn search text into a safe ILIKE pattern (escape % _ \\)."""
    escaped = text.strip()
    for char in ("\\", "%", "_"):
        escaped = escaped.replace(char, "\\" + char)
    return f"%{escaped}%"


def _paginate(db: Session, query, sort_clause, page: int, per_page: int) -> PageResult:
    """Count rows, clamp the page number and fetch one page in sorted order."""
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    total_pages = math.ceil(total / per_page) if total else 0
    if total_pages == 0:
        return PageResult(items=[], total=0, page=1, per_page=per_page, total_pages=0)
    page = min(max(page, 1), total_pages)
    items = list(
        db.scalars(
            query.order_by(*sort_clause).offset((page - 1) * per_page).limit(per_page)
        )
    )
    return PageResult(
        items=items, total=total, page=page, per_page=per_page, total_pages=total_pages
    )


# --------------------------- Rating and image helpers ---------------------------


def rating_map(
    db: Session, listing_type: str, listing_ids: list[int]
) -> dict[int, tuple[float, int]]:
    """Average rating and review count from published reviews, per listing."""
    if not listing_ids:
        return {}
    column = getattr(Review, LISTING_ID_COLUMNS[listing_type])
    rows = db.execute(
        select(column, func.avg(Review.rating), func.count(Review.id))
        .where(Review.moderation_status == "published", column.in_(listing_ids))
        .group_by(column)
    ).all()
    return {row[0]: (round(float(row[1]), 2), int(row[2])) for row in rows}


def primary_image_map(
    db: Session, listing_type: str, listing_ids: list[int]
) -> dict[int, str]:
    """Path of the main photo for each listing that has photos."""
    if not listing_ids:
        return {}
    column_name = LISTING_ID_COLUMNS[listing_type]
    column = getattr(ServiceImage, column_name)
    images = db.scalars(
        select(ServiceImage)
        .where(column.in_(listing_ids))
        .order_by(
            ServiceImage.is_primary.desc(), ServiceImage.sort_order.asc(), ServiceImage.id.asc()
        )
    )
    result: dict[int, str] = {}
    for image in images:
        result.setdefault(getattr(image, column_name), image.file_path)
    return result


# ------------------------------- Accommodation -------------------------------


def search_accommodations(
    db: Session,
    *,
    q: str | None = None,
    district_id: int | None = None,
    category_id: int | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    min_rating: int | None = None,
    facilities: list[str] | None = None,
    homestay_only: bool = False,
    hotels_only: bool = False,
    sort: str = "newest",
    page: int = 1,
    per_page: int = 9,
) -> PageResult:
    """Search approved accommodation with real database filters."""
    avg_subquery = (
        select(
            Review.accommodation_id.label("listing_id"),
            func.avg(Review.rating).label("avg_rating"),
        )
        .where(
            Review.moderation_status == "published",
            Review.accommodation_id.is_not(None),
        )
        .group_by(Review.accommodation_id)
        .subquery()
    )

    query = select(Accommodation).where(Accommodation.status == "approved")

    if q and q.strip():
        pattern = like_pattern(q)
        query = query.where(
            or_(
                Accommodation.name.ilike(pattern, escape="\\"),
                Accommodation.description.ilike(pattern, escape="\\"),
                Accommodation.address.ilike(pattern, escape="\\"),
                Accommodation.district.has(District.name.ilike(pattern, escape="\\")),
            )
        )
    if district_id is not None:
        query = query.where(Accommodation.district_id == district_id)
    if category_id is not None:
        query = query.where(Accommodation.category_id == category_id)
    if homestay_only:
        query = query.where(
            Accommodation.category.has(ServiceCategory.slug.in_(HOMESTAY_SLUGS))
        )
    if hotels_only:
        query = query.where(
            Accommodation.category.has(ServiceCategory.slug.in_(HOTEL_SLUGS))
        )

    # Price range overlap: the listing has at least one room price inside the range.
    if max_price is not None:
        query = query.where(
            or_(
                Accommodation.price_min <= max_price,
                and_(
                    Accommodation.price_min.is_(None),
                    Accommodation.price_max <= max_price,
                ),
            )
        )
    if min_price is not None:
        query = query.where(
            or_(
                Accommodation.price_max >= min_price,
                and_(
                    Accommodation.price_max.is_(None),
                    Accommodation.price_min >= min_price,
                ),
            )
        )

    # A listing must have every selected facility.
    for facility in facilities or []:
        name = facility.strip()
        if not name:
            continue
        query = query.where(
            select(AccommodationFacility.id)
            .where(
                AccommodationFacility.accommodation_id == Accommodation.id,
                func.lower(AccommodationFacility.name) == name.lower(),
            )
            .exists()
        )

    if min_rating is not None:
        query = query.outerjoin(
            avg_subquery, avg_subquery.c.listing_id == Accommodation.id
        ).where(func.coalesce(avg_subquery.c.avg_rating, 0) >= min_rating)

    if sort == "price_low":
        sort_clause = (Accommodation.price_min.asc().nulls_last(), Accommodation.id.asc())
    elif sort == "rating":
        query = query.outerjoin(
            avg_subquery, avg_subquery.c.listing_id == Accommodation.id
        )
        sort_clause = (
            func.coalesce(avg_subquery.c.avg_rating, 0).desc(),
            Accommodation.id.asc(),
        )
    else:
        sort_clause = (Accommodation.created_at.desc(), Accommodation.id.desc())

    return _paginate(db, query, sort_clause, page, per_page)


def get_public_accommodation(db: Session, listing_id: int) -> Accommodation | None:
    return db.scalar(
        select(Accommodation).where(
            Accommodation.id == listing_id, Accommodation.status == "approved"
        )
    )


# -------------------------------- Transport --------------------------------


def search_transport(
    db: Session,
    *,
    q: str | None = None,
    origin_district_id: int | None = None,
    destination_district_id: int | None = None,
    category_id: int | None = None,
    min_capacity: int | None = None,
    max_price: Decimal | None = None,
    provider: str | None = None,
    sort: str = "newest",
    page: int = 1,
    per_page: int = 9,
) -> PageResult:
    """Search approved transport services. Origin and destination match routes."""
    query = select(TransportService).where(TransportService.status == "approved")

    if q and q.strip():
        pattern = like_pattern(q)
        query = query.where(
            or_(
                TransportService.title.ilike(pattern, escape="\\"),
                TransportService.description.ilike(pattern, escape="\\"),
                TransportService.vehicle_type.ilike(pattern, escape="\\"),
                TransportService.service_area.ilike(pattern, escape="\\"),
                TransportService.provider.has(
                    ServiceProvider.business_name.ilike(pattern, escape="\\")
                ),
            )
        )
    if category_id is not None:
        query = query.where(TransportService.category_id == category_id)
    if origin_district_id is not None:
        query = query.where(
            select(TransportRoute.id)
            .where(
                TransportRoute.transport_service_id == TransportService.id,
                TransportRoute.origin_district_id == origin_district_id,
            )
            .exists()
        )
    if destination_district_id is not None:
        query = query.where(
            select(TransportRoute.id)
            .where(
                TransportRoute.transport_service_id == TransportService.id,
                TransportRoute.destination_district_id == destination_district_id,
            )
            .exists()
        )
    if min_capacity is not None:
        query = query.where(TransportService.capacity >= min_capacity)
    if max_price is not None:
        query = query.where(
            or_(
                TransportService.price_min <= max_price,
                and_(
                    TransportService.price_min.is_(None),
                    TransportService.price_max <= max_price,
                ),
            )
        )
    if provider and provider.strip():
        pattern = like_pattern(provider)
        query = query.where(
            TransportService.provider.has(
                ServiceProvider.business_name.ilike(pattern, escape="\\")
            )
        )

    if sort == "price_low":
        sort_clause = (
            TransportService.price_min.asc().nulls_last(),
            TransportService.id.asc(),
        )
    else:
        sort_clause = (TransportService.created_at.desc(), TransportService.id.desc())

    return _paginate(db, query, sort_clause, page, per_page)


def get_public_transport(db: Session, listing_id: int) -> TransportService | None:
    return db.scalar(
        select(TransportService).where(
            TransportService.id == listing_id, TransportService.status == "approved"
        )
    )


# ----------------------------- Tourism services -----------------------------


def search_tourism(
    db: Session,
    *,
    q: str | None = None,
    category_id: int | None = None,
    district_id: int | None = None,
    max_price: Decimal | None = None,
    sort: str = "newest",
    page: int = 1,
    per_page: int = 9,
) -> PageResult:
    """Search approved tourism services. District filter uses the provider's district."""
    query = select(TourismService).where(TourismService.status == "approved")

    if q and q.strip():
        pattern = like_pattern(q)
        query = query.where(
            or_(
                TourismService.name.ilike(pattern, escape="\\"),
                TourismService.description.ilike(pattern, escape="\\"),
                TourismService.service_area.ilike(pattern, escape="\\"),
                TourismService.provider.has(
                    ServiceProvider.business_name.ilike(pattern, escape="\\")
                ),
            )
        )
    if category_id is not None:
        query = query.where(TourismService.category_id == category_id)
    if district_id is not None:
        query = query.where(
            TourismService.provider.has(ServiceProvider.district_id == district_id)
        )
    if max_price is not None:
        query = query.where(TourismService.price <= max_price)

    if sort == "price_low":
        sort_clause = (TourismService.price.asc().nulls_last(), TourismService.id.asc())
    else:
        sort_clause = (TourismService.created_at.desc(), TourismService.id.desc())

    return _paginate(db, query, sort_clause, page, per_page)


def get_public_tourism(db: Session, listing_id: int) -> TourismService | None:
    return db.scalar(
        select(TourismService).where(
            TourismService.id == listing_id, TourismService.status == "approved"
        )
    )


# -------------------------- Shared detail data helpers -----------------------


def reviews_for(db: Session, listing_type: str, listing_id: int) -> list[Review]:
    """Published reviews for one listing, newest first."""
    column = getattr(Review, LISTING_ID_COLUMNS[listing_type])
    return list(
        db.scalars(
            select(Review)
            .where(column == listing_id, Review.moderation_status == "published")
            .order_by(Review.created_at.desc(), Review.id.desc())
        )
    )


def images_for(db: Session, listing_type: str, listing_id: int) -> list[ServiceImage]:
    column = getattr(ServiceImage, LISTING_ID_COLUMNS[listing_type])
    return list(
        db.scalars(
            select(ServiceImage)
            .where(column == listing_id)
            .order_by(
                ServiceImage.is_primary.desc(),
                ServiceImage.sort_order.asc(),
                ServiceImage.id.asc(),
            )
        )
    )


def price_range_text(
    price_min: Decimal | None, price_max: Decimal | None, unit: str = ""
) -> str:
    """Readable price text for cards, for example 'NPR 3,500 - 6,500 / night'."""
    if price_min is None and price_max is None:
        return "Price not set"

    def fmt(value: Decimal) -> str:
        return f"NPR {value:,.0f}"

    if price_min is not None and price_max is not None:
        text = fmt(price_min) if price_min == price_max else f"{fmt(price_min)} - {fmt(price_max)}"
    elif price_min is not None:
        text = f"From {fmt(price_min)}"
    else:
        text = f"Up to {fmt(price_max)}"
    return f"{text} {unit}".strip()


def single_price_text(
    price: Decimal | None, unit: str | None = None, empty: str = "Ask for price"
) -> str:
    if price is None:
        return empty
    return f"NPR {price:,.0f}" + (f" {unit}" if unit else "")


# ------------------------------ Card builders -------------------------------


def accommodation_cards(db: Session, accommodations: list) -> list[dict]:
    ids = [item.id for item in accommodations]
    ratings = rating_map(db, "accommodation", ids)
    images = primary_image_map(db, "accommodation", ids)
    cards = []
    for item in accommodations:
        average, count = ratings.get(item.id, (None, 0))
        location = item.district.name
        if item.municipality is not None:
            location += f", {item.municipality.name}"
        cards.append(
            {
                "title": item.name,
                "url": f"/accommodations/{item.id}",
                "category": item.category.name,
                "location": location,
                "price": price_range_text(item.price_min, item.price_max, "per night"),
                "rating": average,
                "review_count": count,
                "image": images.get(item.id),
                "is_homestay": item.category.slug in HOMESTAY_SLUGS,
            }
        )
    return cards


def transport_cards(db: Session, services: list) -> list[dict]:
    ids = [item.id for item in services]
    ratings = rating_map(db, "transport", ids)
    images = primary_image_map(db, "transport", ids)
    cards = []
    for item in services:
        average, count = ratings.get(item.id, (None, 0))
        cards.append(
            {
                "title": item.title,
                "url": f"/transport/{item.id}",
                "category": item.category.name,
                "location": item.service_area or item.provider.district.name,
                "price": price_range_text(item.price_min, item.price_max, item.price_note or ""),
                "rating": average,
                "review_count": count,
                "image": images.get(item.id),
                "capacity": item.capacity,
            }
        )
    return cards


def tourism_cards(db: Session, services: list) -> list[dict]:
    ids = [item.id for item in services]
    ratings = rating_map(db, "tourism", ids)
    images = primary_image_map(db, "tourism", ids)
    cards = []
    for item in services:
        average, count = ratings.get(item.id, (None, 0))
        cards.append(
            {
                "title": item.name,
                "url": f"/tourism-services/{item.id}",
                "category": item.category.name,
                "location": item.service_area or item.provider.district.name,
                "price": single_price_text(item.price, item.price_unit),
                "rating": average,
                "review_count": count,
                "image": images.get(item.id),
            }
        )
    return cards


# --------------------------- API serialisation ------------------------------


def _provider_contact(provider: ServiceProvider) -> dict:
    return {
        "id": provider.id,
        "business_name": provider.business_name,
        "contact_email": provider.contact_email,
        "contact_phone": provider.contact_phone,
        "address": provider.address,
    }


def _image_infos(db: Session, listing_type: str, listing_id: int) -> list[dict]:
    return [
        {"file_path": image.file_path, "caption": image.caption, "is_primary": image.is_primary}
        for image in images_for(db, listing_type, listing_id)
    ]


def _rating_info(ratings: dict[int, tuple[float, int]], listing_id: int) -> dict:
    average, count = ratings.get(listing_id, (None, 0))
    return {"average": average, "count": count}


def serialize_accommodation_card(
    item: Accommodation, ratings: dict, images: dict[int, str]
) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "category": item.category.name,
        "district": item.district.name,
        "municipality": item.municipality.name if item.municipality else None,
        "price_min": item.price_min,
        "price_max": item.price_max,
        "rating": _rating_info(ratings, item.id),
        "primary_image": images.get(item.id),
        "is_homestay": item.category.slug in HOMESTAY_SLUGS,
    }


def serialize_accommodation_detail(db: Session, item: Accommodation) -> dict:
    card = serialize_accommodation_card(
        item,
        rating_map(db, "accommodation", [item.id]),
        primary_image_map(db, "accommodation", [item.id]),
    )
    card.update(
        {
            "description": item.description,
            "address": item.address,
            "availability_note": item.availability_note,
            "destination": item.destination.name if item.destination else None,
            "facilities": [facility.name for facility in item.facilities],
            "rooms": [
                {
                    "room_type": room.room_type,
                    "capacity": room.capacity,
                    "price_per_night": room.price_per_night,
                }
                for room in item.rooms
            ],
            "host_name": item.host_name,
            "room_capacity": item.room_capacity,
            "meals_available": item.meals_available,
            "cultural_activities": item.cultural_activities,
            "provider": _provider_contact(item.provider),
            "images": _image_infos(db, "accommodation", item.id),
        }
    )
    return card


def serialize_transport_card(
    item: TransportService, ratings: dict, images: dict[int, str]
) -> dict:
    return {
        "id": item.id,
        "title": item.title,
        "category": item.category.name,
        "vehicle_type": item.vehicle_type,
        "capacity": item.capacity,
        "price_min": item.price_min,
        "price_max": item.price_max,
        "price_note": item.price_note,
        "service_area": item.service_area,
        "provider_name": item.provider.business_name,
        "provider_district": item.provider.district.name,
        "rating": _rating_info(ratings, item.id),
        "primary_image": images.get(item.id),
    }


def serialize_transport_detail(db: Session, item: TransportService) -> dict:
    card = serialize_transport_card(
        item,
        rating_map(db, "transport", [item.id]),
        primary_image_map(db, "transport", [item.id]),
    )
    card.update(
        {
            "description": item.description,
            "availability_note": item.availability_note,
            "routes": [
                {
                    "origin_name": route.origin_name,
                    "origin_district": (
                        route.origin_district.name if route.origin_district else None
                    ),
                    "destination_name": route.destination_name,
                    "destination_district": (
                        route.destination_district.name
                        if route.destination_district
                        else None
                    ),
                    "departure_time": (
                        route.departure_time.strftime("%H:%M")
                        if route.departure_time
                        else None
                    ),
                    "estimated_fare": route.estimated_fare,
                    "duration_hours": route.duration_hours,
                }
                for route in item.routes
            ],
            "provider": _provider_contact(item.provider),
            "images": _image_infos(db, "transport", item.id),
        }
    )
    return card


def serialize_tourism_card(
    item: TourismService, ratings: dict, images: dict[int, str]
) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "category": item.category.name,
        "service_area": item.service_area,
        "price": item.price,
        "price_unit": item.price_unit,
        "provider_name": item.provider.business_name,
        "district": item.provider.district.name,
        "rating": _rating_info(ratings, item.id),
        "primary_image": images.get(item.id),
    }


def serialize_tourism_detail(db: Session, item: TourismService) -> dict:
    card = serialize_tourism_card(
        item,
        rating_map(db, "tourism", [item.id]),
        primary_image_map(db, "tourism", [item.id]),
    )
    card.update(
        {
            "description": item.description,
            "availability_note": item.availability_note,
            "provider": _provider_contact(item.provider),
            "images": _image_infos(db, "tourism", item.id),
        }
    )
    return card
