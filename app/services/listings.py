"""Create, edit and delete listings for the logged-in provider.

Every function takes the provider and checks that the listing belongs to that
provider. A provider can never change another provider's listing.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Accommodation,
    AccommodationFacility,
    AccommodationRoom,
    Destination,
    District,
    Municipality,
    ServiceCategory,
    ServiceImage,
    ServiceProvider,
    TourismService,
    TransportRoute,
    TransportService,
)
from app.schemas.listing import (
    AccommodationForm,
    RoomInput,
    RouteInput,
    TourismForm,
    TransportForm,
)

LISTING_MODELS = {
    "accommodation": Accommodation,
    "transport": TransportService,
    "tourism": TourismService,
}

MAX_FACILITIES = 20
MAX_ROOMS = 10
MAX_ROUTES = 15


class ListingError(Exception):
    """The submitted listing data is not valid."""


class ListingNotFound(Exception):
    """The listing does not exist or belongs to another provider."""


def parse_facilities(text: str | None) -> list[str]:
    """Turn "Wi-Fi, Hot water, Parking" into a short list without duplicates."""
    if not text:
        return []
    facilities: list[str] = []
    seen: set[str] = set()
    for part in text.split(","):
        name = " ".join(part.split())
        if not name:
            continue
        key = name.lower()
        if key in seen:
            continue
        if len(name) > 60:
            raise ListingError("Each facility name can be at most 60 characters.")
        seen.add(key)
        facilities.append(name)
    if len(facilities) > MAX_FACILITIES:
        raise ListingError(f"A listing can have at most {MAX_FACILITIES} facilities.")
    return facilities


def _get_listing_category(
    db: Session, category_id: int, group_name: str
) -> ServiceCategory:
    """Category must be an active level-1 type of the right group."""
    category = db.get(ServiceCategory, category_id)
    if (
        category is None
        or not category.is_active
        or category.parent_id is None
        or category.group_name != group_name
    ):
        raise ListingError("Choose a valid service type.")
    return category


def _get_district_and_municipality(
    db: Session, district_id: int, municipality_id: int | None
) -> tuple[District, Municipality | None]:
    district = db.get(District, district_id)
    if district is None:
        raise ListingError("Choose a valid district.")
    municipality = None
    if municipality_id is not None:
        municipality = db.get(Municipality, municipality_id)
        if municipality is None or municipality.district_id != district.id:
            raise ListingError("Choose a municipality inside the selected district.")
    return district, municipality


def _get_destination_id(db: Session, destination_id: int | None) -> int | None:
    if destination_id is None:
        return None
    destination = db.get(Destination, destination_id)
    if destination is None:
        raise ListingError("Choose a valid destination.")
    return destination.id


def get_own_listing(
    db: Session, provider_id: int, listing_type: str, listing_id: int
):
    model = LISTING_MODELS.get(listing_type)
    if model is None:
        raise ListingNotFound()
    listing = db.scalar(
        select(model).where(model.id == listing_id, model.provider_id == provider_id)
    )
    if listing is None:
        raise ListingNotFound()
    return listing


def get_approved_listing(db: Session, listing_type: str, listing_id: int):
    """Return one approved listing of any type, or None. Used by enquiries, reviews and favourites."""
    model = LISTING_MODELS.get(listing_type)
    if model is None:
        return None
    return db.scalar(
        select(model).where(model.id == listing_id, model.status == "approved")
    )


def listing_title(listing) -> str:
    """Accommodation, transport and tourism models use different title fields."""
    return getattr(listing, "name", None) or getattr(listing, "title", "")


def get_provider_listings(db: Session, provider_id: int) -> dict[str, list]:
    """All listings of one provider, grouped by type, newest first."""
    return {
        "accommodations": list(
            db.scalars(
                select(Accommodation)
                .where(Accommodation.provider_id == provider_id)
                .order_by(Accommodation.created_at.desc())
            )
        ),
        "transport_services": list(
            db.scalars(
                select(TransportService)
                .where(TransportService.provider_id == provider_id)
                .order_by(TransportService.created_at.desc())
            )
        ),
        "tourism_services": list(
            db.scalars(
                select(TourismService)
                .where(TourismService.provider_id == provider_id)
                .order_by(TourismService.created_at.desc())
            )
        ),
    }


def _image_paths_for_accommodation(db: Session, accommodation_id: int) -> list[str]:
    return [
        image.file_path
        for image in db.scalars(
            select(ServiceImage).where(ServiceImage.accommodation_id == accommodation_id)
        )
    ]


# ---------------------------- Accommodation ----------------------------


def create_accommodation(
    db: Session,
    provider: ServiceProvider,
    form: AccommodationForm,
    rooms: list[RoomInput],
) -> Accommodation:
    if len(rooms) > MAX_ROOMS:
        raise ListingError(f"A listing can have at most {MAX_ROOMS} room types.")
    category = _get_listing_category(db, form.category_id, "accommodation")
    district, municipality = _get_district_and_municipality(
        db, form.district_id, form.municipality_id
    )
    destination_id = _get_destination_id(db, form.destination_id)

    accommodation = Accommodation(
        provider_id=provider.id,
        category_id=category.id,
        name=form.name,
        description=form.description,
        address=form.address,
        district_id=district.id,
        municipality_id=municipality.id if municipality else None,
        destination_id=destination_id,
        price_min=form.price_min,
        price_max=form.price_max,
        availability_note=form.availability_note,
        host_name=form.host_name,
        room_capacity=form.room_capacity,
        meals_available=form.meals_available,
        cultural_activities=form.cultural_activities,
        # New listings wait for admin approval before they become public.
        status="pending",
    )
    for room in rooms:
        accommodation.rooms.append(
            AccommodationRoom(
                room_type=room.room_type,
                capacity=room.capacity,
                price_per_night=room.price_per_night,
            )
        )
    for facility_name in parse_facilities(form.facilities):
        accommodation.facilities.append(AccommodationFacility(name=facility_name))
    db.add(accommodation)
    db.commit()
    db.refresh(accommodation)
    return accommodation


def update_accommodation(
    db: Session,
    provider: ServiceProvider,
    listing_id: int,
    form: AccommodationForm,
    rooms: list[RoomInput],
) -> Accommodation:
    if len(rooms) > MAX_ROOMS:
        raise ListingError(f"A listing can have at most {MAX_ROOMS} room types.")
    accommodation = get_own_listing(db, provider.id, "accommodation", listing_id)
    category = _get_listing_category(db, form.category_id, "accommodation")
    district, municipality = _get_district_and_municipality(
        db, form.district_id, form.municipality_id
    )
    destination_id = _get_destination_id(db, form.destination_id)

    accommodation.category_id = category.id
    accommodation.name = form.name
    accommodation.description = form.description
    accommodation.address = form.address
    accommodation.district_id = district.id
    accommodation.municipality_id = municipality.id if municipality else None
    accommodation.destination_id = destination_id
    accommodation.price_min = form.price_min
    accommodation.price_max = form.price_max
    accommodation.availability_note = form.availability_note
    accommodation.host_name = form.host_name
    accommodation.room_capacity = form.room_capacity
    accommodation.meals_available = form.meals_available
    accommodation.cultural_activities = form.cultural_activities

    # Replace room types and facilities with the submitted lists.
    # Flush the deletes first, so a new row can reuse an existing room type
    # or facility name without breaking the unique constraints.
    accommodation.rooms.clear()
    accommodation.facilities.clear()
    db.flush()
    for room in rooms:
        accommodation.rooms.append(
            AccommodationRoom(
                room_type=room.room_type,
                capacity=room.capacity,
                price_per_night=room.price_per_night,
            )
        )
    for facility_name in parse_facilities(form.facilities):
        accommodation.facilities.append(AccommodationFacility(name=facility_name))

    # Any edit needs a fresh admin check before the listing is public again.
    accommodation.status = "pending"
    accommodation.admin_note = None
    accommodation.reviewed_by_id = None
    accommodation.reviewed_at = None

    db.commit()
    db.refresh(accommodation)
    return accommodation


def delete_accommodation(
    db: Session, provider: ServiceProvider, listing_id: int
) -> list[str]:
    """Delete the listing and return the image paths to remove from disk."""
    accommodation = get_own_listing(db, provider.id, "accommodation", listing_id)
    paths = _image_paths_for_accommodation(db, accommodation.id)
    db.delete(accommodation)
    db.commit()
    return paths


# ------------------------------ Transport ------------------------------


def _validate_routes(db: Session, routes: list[RouteInput]) -> None:
    if len(routes) > MAX_ROUTES:
        raise ListingError(f"A transport listing can have at most {MAX_ROUTES} routes.")
    for route in routes:
        for district_id in (route.origin_district_id, route.destination_district_id):
            if district_id is not None and db.get(District, district_id) is None:
                raise ListingError("Choose a valid district for each route.")


def _build_route(route: RouteInput) -> TransportRoute:
    return TransportRoute(
        origin_name=route.origin_name,
        origin_district_id=route.origin_district_id,
        destination_name=route.destination_name,
        destination_district_id=route.destination_district_id,
        departure_time=route.departure_time,
        estimated_fare=route.estimated_fare,
        duration_hours=route.duration_hours,
    )


def create_transport(
    db: Session,
    provider: ServiceProvider,
    form: TransportForm,
    routes: list[RouteInput],
) -> TransportService:
    _validate_routes(db, routes)
    category = _get_listing_category(db, form.category_id, "transport")
    service = TransportService(
        provider_id=provider.id,
        category_id=category.id,
        title=form.title,
        description=form.description,
        vehicle_type=form.vehicle_type,
        capacity=form.capacity,
        price_min=form.price_min,
        price_max=form.price_max,
        price_note=form.price_note,
        service_area=form.service_area,
        availability_note=form.availability_note,
        status="pending",
    )
    for route in routes:
        service.routes.append(_build_route(route))
    db.add(service)
    db.commit()
    db.refresh(service)
    return service


def update_transport(
    db: Session,
    provider: ServiceProvider,
    listing_id: int,
    form: TransportForm,
    routes: list[RouteInput],
) -> TransportService:
    _validate_routes(db, routes)
    service = get_own_listing(db, provider.id, "transport", listing_id)
    category = _get_listing_category(db, form.category_id, "transport")

    service.category_id = category.id
    service.title = form.title
    service.description = form.description
    service.vehicle_type = form.vehicle_type
    service.capacity = form.capacity
    service.price_min = form.price_min
    service.price_max = form.price_max
    service.price_note = form.price_note
    service.service_area = form.service_area
    service.availability_note = form.availability_note

    service.routes.clear()
    db.flush()
    for route in routes:
        service.routes.append(_build_route(route))

    service.status = "pending"
    service.admin_note = None
    service.reviewed_by_id = None
    service.reviewed_at = None

    db.commit()
    db.refresh(service)
    return service


def delete_transport(
    db: Session, provider: ServiceProvider, listing_id: int
) -> list[str]:
    service = get_own_listing(db, provider.id, "transport", listing_id)
    paths = [
        image.file_path
        for image in db.scalars(
            select(ServiceImage).where(
                ServiceImage.transport_service_id == service.id
            )
        )
    ]
    db.delete(service)
    db.commit()
    return paths


# --------------------------- Tourism services --------------------------


def create_tourism(
    db: Session, provider: ServiceProvider, form: TourismForm
) -> TourismService:
    category = _get_listing_category(db, form.category_id, "tourism")
    service = TourismService(
        provider_id=provider.id,
        category_id=category.id,
        name=form.name,
        description=form.description,
        price=form.price,
        price_unit=form.price_unit,
        service_area=form.service_area,
        availability_note=form.availability_note,
        status="pending",
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    return service


def update_tourism(
    db: Session,
    provider: ServiceProvider,
    listing_id: int,
    form: TourismForm,
) -> TourismService:
    service = get_own_listing(db, provider.id, "tourism", listing_id)
    category = _get_listing_category(db, form.category_id, "tourism")

    service.category_id = category.id
    service.name = form.name
    service.description = form.description
    service.price = form.price
    service.price_unit = form.price_unit
    service.service_area = form.service_area
    service.availability_note = form.availability_note

    service.status = "pending"
    service.admin_note = None
    service.reviewed_by_id = None
    service.reviewed_at = None

    db.commit()
    db.refresh(service)
    return service


def delete_tourism(
    db: Session, provider: ServiceProvider, listing_id: int
) -> list[str]:
    service = get_own_listing(db, provider.id, "tourism", listing_id)
    paths = [
        image.file_path
        for image in db.scalars(
            select(ServiceImage).where(ServiceImage.tourism_service_id == service.id)
        )
    ]
    db.delete(service)
    db.commit()
    return paths
