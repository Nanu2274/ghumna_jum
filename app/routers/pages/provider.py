from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_optional_user
from app.models import (
    Destination,
    District,
    Municipality,
    Province,
    ServiceCategory,
    ServiceProvider,
    User,
)
from app.schemas.listing import (
    AccommodationForm,
    RoomInput,
    RouteInput,
    TourismForm,
    TransportForm,
)
from app.schemas.provider import ProviderProfileBase
from app.services import images as image_service
from app.services import listings as listing_service
from app.services.dashboard import provider_stats
from app.services.listings import ListingError, ListingNotFound
from app.services.search import rating_map, reviews_for
from app.services.providers import (
    ProviderProfileError,
    create_provider_profile,
    get_provider_by_user,
    get_root_categories,
    update_provider_profile,
)
from app.templating import templates
from app.utils.forms import blank_to_none, first_error_message, safe_next_url
from app.utils.uploads import delete_upload

router = APIRouter(prefix="/provider", tags=["Provider pages"])

EDIT_URLS = {
    "accommodation": "/provider/accommodations",
    "transport": "/provider/transport",
    "tourism": "/provider/tourism",
}


# ----------------------------- Small helpers -----------------------------


def provider_guard(request: Request, user: User | None):
    """Send guests to login and block non-provider users with 403."""
    if user is None:
        next_path = quote(request.url.path, safe="/")
        return RedirectResponse(f"/login?next={next_path}", status_code=303)
    if user.role != "provider":
        raise HTTPException(
            status_code=403, detail="This page is for service providers only."
        )
    return None


def get_approved_provider(
    db: Session, user: User
) -> tuple[ServiceProvider | None, RedirectResponse | None]:
    """Listing changes need a profile, and the profile must be approved."""
    provider = get_provider_by_user(db, user.id)
    if provider is None:
        return None, RedirectResponse("/provider/profile", status_code=303)
    if provider.approval_status != "approved":
        return None, RedirectResponse("/provider/", status_code=303)
    return provider, None


def edit_url(listing_type: str, listing_id: int) -> str:
    base = EDIT_URLS.get(listing_type)
    return f"{base}/{listing_id}/edit" if base else "/provider/"


def form_reference_data(db: Session) -> dict:
    """Provinces, districts, municipalities and destinations for dropdowns."""
    return {
        "provinces": list(db.scalars(select(Province).order_by(Province.name))),
        "districts": list(db.scalars(select(District).order_by(District.name))),
        "municipalities": list(
            db.scalars(select(Municipality).order_by(Municipality.name))
        ),
        "destinations": list(db.scalars(select(Destination).order_by(Destination.name))),
    }


def listing_categories(db: Session, group_name: str) -> list[ServiceCategory]:
    return list(
        db.scalars(
            select(ServiceCategory)
            .where(
                ServiceCategory.group_name == group_name,
                ServiceCategory.parent_id.is_not(None),
                ServiceCategory.is_active.is_(True),
            )
            .order_by(ServiceCategory.sort_order, ServiceCategory.name)
        )
    )


def amount_to_input(value) -> str:
    """Turn Decimal('3500.00') into '3500' for a form input."""
    if value is None:
        return ""
    return format(value.normalize(), "f")


def has_required_values(values: dict, required: list[tuple[str, str]]) -> str | None:
    """Return the first missing-field message, or None when all are filled."""
    for key, message in required:
        if not str(values.get(key, "")).strip():
            return message
    return None


# ------------------------------- Provider home ------------------------------


@router.get("/")
def provider_home(
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard

    provider = get_provider_by_user(db, current_user.id)
    if provider is None:
        return RedirectResponse("/provider/profile", status_code=303)

    listings = listing_service.get_provider_listings(db, provider.id)
    return templates.TemplateResponse(
        request=request,
        name="provider/home.html",
        context={
            "page_title": "Provider dashboard",
            "current_user": current_user,
            "provider": provider,
            "active_tab": "home",
            "stats": provider_stats(db, provider.id),
            **listings,
        },
    )


# ------------------------------ Business profile -----------------------------


def profile_form_values(provider: ServiceProvider | None) -> dict:
    if provider is None:
        return {
            "business_name": "",
            "category_id": "",
            "description": "",
            "contact_email": "",
            "contact_phone": "",
            "address": "",
            "province_id": "",
            "district_id": "",
            "municipality_id": "",
        }
    return {
        "business_name": provider.business_name,
        "category_id": str(provider.category_id),
        "description": provider.description or "",
        "contact_email": provider.contact_email,
        "contact_phone": provider.contact_phone,
        "address": provider.address or "",
        "province_id": str(provider.province_id),
        "district_id": str(provider.district_id),
        "municipality_id": (
            str(provider.municipality_id) if provider.municipality_id else ""
        ),
    }


def render_profile_form(
    request: Request,
    current_user: User,
    provider: ServiceProvider | None,
    db: Session,
    form: dict,
    error: str | None,
    status_code: int = 200,
):
    return templates.TemplateResponse(
        request=request,
        name="provider/profile_form.html",
        context={
            "page_title": "Business profile",
            "current_user": current_user,
            "provider": provider,
            "active_tab": "profile",
            "form": form,
            "error": error,
            "categories": get_root_categories(db),
            **form_reference_data(db),
        },
        status_code=status_code,
    )


@router.get("/profile")
def profile_page(
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard

    provider = get_provider_by_user(db, current_user.id)
    return render_profile_form(
        request, current_user, provider, db, profile_form_values(provider), None
    )


@router.post("/profile")
def profile_submit(
    request: Request,
    business_name: str = Form(""),
    category_id: str = Form(""),
    description: str = Form(""),
    contact_email: str = Form(""),
    contact_phone: str = Form(""),
    address: str = Form(""),
    province_id: str = Form(""),
    district_id: str = Form(""),
    municipality_id: str = Form(""),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard

    provider = get_provider_by_user(db, current_user.id)
    form = {
        "business_name": business_name,
        "category_id": category_id,
        "description": description,
        "contact_email": contact_email,
        "contact_phone": contact_phone,
        "address": address,
        "province_id": province_id,
        "district_id": district_id,
        "municipality_id": municipality_id,
    }

    error = has_required_values(
        form,
        [
            ("business_name", "Business name is required."),
            ("category_id", "Choose a main business category."),
            ("contact_email", "Contact email is required."),
            ("contact_phone", "Contact phone is required."),
            ("province_id", "Choose a province."),
            ("district_id", "Choose a district."),
        ],
    )

    data = None
    if error is None:
        try:
            data = ProviderProfileBase(
                business_name=business_name,
                category_id=category_id,
                description=blank_to_none(description),
                contact_email=contact_email,
                contact_phone=contact_phone,
                address=blank_to_none(address),
                province_id=province_id,
                district_id=district_id,
                municipality_id=blank_to_none(municipality_id),
            )
        except ValidationError as exc:
            error = first_error_message(exc)

    if error is None:
        try:
            if provider is None:
                provider = create_provider_profile(db, current_user, data)
            else:
                provider = update_provider_profile(db, provider, data)
        except ProviderProfileError as exc:
            error = str(exc)

    if error is not None:
        return render_profile_form(
            request, current_user, provider, db, form, error, status_code=400
        )

    return RedirectResponse("/provider/", status_code=303)


# ----------------------------- Accommodation pages ---------------------------


def parse_accommodation_form(raw: dict) -> AccommodationForm:
    missing = has_required_values(
        raw,
        [
            ("name", "Accommodation name is required."),
            ("category_id", "Choose an accommodation type."),
            ("district_id", "Choose a district."),
        ],
    )
    if missing:
        raise ValueError(missing)
    try:
        return AccommodationForm(
            name=raw["name"],
            category_id=raw["category_id"],
            description=blank_to_none(raw["description"]),
            address=blank_to_none(raw["address"]),
            district_id=raw["district_id"],
            municipality_id=blank_to_none(raw["municipality_id"]),
            destination_id=blank_to_none(raw["destination_id"]),
            price_min=blank_to_none(raw["price_min"]),
            price_max=blank_to_none(raw["price_max"]),
            availability_note=blank_to_none(raw["availability_note"]),
            host_name=blank_to_none(raw["host_name"]),
            room_capacity=blank_to_none(raw["room_capacity"]),
            meals_available=blank_to_none(raw["meals_available"]),
            cultural_activities=blank_to_none(raw["cultural_activities"]),
            facilities=blank_to_none(raw["facilities"]),
        )
    except ValidationError as exc:
        raise ValueError(first_error_message(exc))


def parse_room_rows(
    room_type: list[str], capacity: list[str], price: list[str]
) -> tuple[list[RoomInput], list[dict]]:
    """Turn the repeated room row inputs into RoomInput objects."""
    count = max([len(room_type), len(capacity), len(price)], default=0)
    rooms: list[RoomInput] = []
    raw_rows: list[dict] = []
    for index in range(count):
        row = {
            "room_type": room_type[index].strip() if index < len(room_type) else "",
            "capacity": capacity[index].strip() if index < len(capacity) else "",
            "price_per_night": price[index].strip() if index < len(price) else "",
        }
        if not any(row.values()):
            continue
        raw_rows.append(row)
        try:
            rooms.append(
                RoomInput(
                    room_type=row["room_type"],
                    capacity=row["capacity"],
                    price_per_night=row["price_per_night"],
                )
            )
        except ValidationError as exc:
            raise ValueError(f"Room row {len(raw_rows)}: {first_error_message(exc)}")
    return rooms, raw_rows


def accommodation_form_values(accommodation) -> tuple[dict, list[dict]]:
    form = {
        "name": accommodation.name,
        "category_id": str(accommodation.category_id),
        "description": accommodation.description or "",
        "address": accommodation.address or "",
        "district_id": str(accommodation.district_id),
        "municipality_id": (
            str(accommodation.municipality_id) if accommodation.municipality_id else ""
        ),
        "destination_id": (
            str(accommodation.destination_id) if accommodation.destination_id else ""
        ),
        "price_min": amount_to_input(accommodation.price_min),
        "price_max": amount_to_input(accommodation.price_max),
        "availability_note": accommodation.availability_note or "",
        "host_name": accommodation.host_name or "",
        "room_capacity": (
            str(accommodation.room_capacity) if accommodation.room_capacity else ""
        ),
        "meals_available": accommodation.meals_available or "",
        "cultural_activities": accommodation.cultural_activities or "",
        "facilities": ", ".join(f.name for f in accommodation.facilities),
    }
    rooms = [
        {
            "room_type": room.room_type,
            "capacity": str(room.capacity),
            "price_per_night": amount_to_input(room.price_per_night),
        }
        for room in accommodation.rooms
    ]
    return form, rooms


def render_accommodation_form(
    request: Request,
    current_user: User,
    db: Session,
    form: dict,
    rooms: list[dict],
    listing=None,
    error: str | None = None,
    image_error: str | None = None,
    status_code: int = 200,
):
    return templates.TemplateResponse(
        request=request,
        name="provider/accommodation_form.html",
        context={
            "page_title": (
                f"Edit {listing.name}" if listing is not None else "Add accommodation"
            ),
            "current_user": current_user,
            "active_tab": "home",
            "form": form,
            "rooms": rooms,
            "listing": listing,
            "error": error,
            "image_error": image_error,
            "categories": listing_categories(db, "accommodation"),
            "images": (
                image_service.list_images(db, "accommodation", listing.id)
                if listing is not None
                else []
            ),
            "reviews": (
                reviews_for(db, "accommodation", listing.id)
                if listing is not None
                else []
            ),
            "rating": (
                rating_map(db, "accommodation", [listing.id]).get(listing.id, (None, 0))[0]
                if listing is not None
                else None
            ),
            "review_count": (
                rating_map(db, "accommodation", [listing.id]).get(listing.id, (None, 0))[1]
                if listing is not None
                else 0
            ),
            **form_reference_data(db),
        },
        status_code=status_code,
    )


@router.get("/accommodations/new")
def accommodation_new_page(
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    form = {
        "name": "",
        "category_id": "",
        "description": "",
        "address": "",
        "district_id": "",
        "municipality_id": "",
        "destination_id": "",
        "price_min": "",
        "price_max": "",
        "availability_note": "",
        "host_name": "",
        "room_capacity": "",
        "meals_available": "",
        "cultural_activities": "",
        "facilities": "",
    }
    return render_accommodation_form(request, current_user, db, form, [])


@router.post("/accommodations/new")
def accommodation_create(
    request: Request,
    name: str = Form(""),
    category_id: str = Form(""),
    description: str = Form(""),
    address: str = Form(""),
    district_id: str = Form(""),
    municipality_id: str = Form(""),
    destination_id: str = Form(""),
    price_min: str = Form(""),
    price_max: str = Form(""),
    availability_note: str = Form(""),
    host_name: str = Form(""),
    room_capacity: str = Form(""),
    meals_available: str = Form(""),
    cultural_activities: str = Form(""),
    facilities: str = Form(""),
    room_row_type: list[str] = Form([]),
    room_row_capacity: list[str] = Form([]),
    room_row_price: list[str] = Form([]),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    form = {
        "name": name,
        "category_id": category_id,
        "description": description,
        "address": address,
        "district_id": district_id,
        "municipality_id": municipality_id,
        "destination_id": destination_id,
        "price_min": price_min,
        "price_max": price_max,
        "availability_note": availability_note,
        "host_name": host_name,
        "room_capacity": room_capacity,
        "meals_available": meals_available,
        "cultural_activities": cultural_activities,
        "facilities": facilities,
    }

    parsed_form = None
    rooms: list[RoomInput] = []
    raw_rooms: list[dict] = []
    error = None
    try:
        parsed_form = parse_accommodation_form(form)
        rooms, raw_rooms = parse_room_rows(
            room_row_type, room_row_capacity, room_row_price
        )
    except ValueError as exc:
        error = str(exc)

    if error is None:
        try:
            accommodation = listing_service.create_accommodation(
                db, provider, parsed_form, rooms
            )
        except ListingError as exc:
            error = str(exc)
        else:
            return RedirectResponse(
                edit_url("accommodation", accommodation.id), status_code=303
            )

    return render_accommodation_form(
        request, current_user, db, form, raw_rooms, error=error, status_code=400
    )


@router.get("/accommodations/{listing_id}/edit")
def accommodation_edit_page(
    listing_id: int,
    request: Request,
    image_error: str | None = None,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    try:
        accommodation = listing_service.get_own_listing(
            db, provider.id, "accommodation", listing_id
        )
    except ListingNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")

    form, rooms = accommodation_form_values(accommodation)
    return render_accommodation_form(
        request, current_user, db, form, rooms, listing=accommodation,
        image_error=image_error,
    )


@router.post("/accommodations/{listing_id}/edit")
def accommodation_update(
    listing_id: int,
    request: Request,
    name: str = Form(""),
    category_id: str = Form(""),
    description: str = Form(""),
    address: str = Form(""),
    district_id: str = Form(""),
    municipality_id: str = Form(""),
    destination_id: str = Form(""),
    price_min: str = Form(""),
    price_max: str = Form(""),
    availability_note: str = Form(""),
    host_name: str = Form(""),
    room_capacity: str = Form(""),
    meals_available: str = Form(""),
    cultural_activities: str = Form(""),
    facilities: str = Form(""),
    room_row_type: list[str] = Form([]),
    room_row_capacity: list[str] = Form([]),
    room_row_price: list[str] = Form([]),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    try:
        accommodation = listing_service.get_own_listing(
            db, provider.id, "accommodation", listing_id
        )
    except ListingNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")

    form = {
        "name": name,
        "category_id": category_id,
        "description": description,
        "address": address,
        "district_id": district_id,
        "municipality_id": municipality_id,
        "destination_id": destination_id,
        "price_min": price_min,
        "price_max": price_max,
        "availability_note": availability_note,
        "host_name": host_name,
        "room_capacity": room_capacity,
        "meals_available": meals_available,
        "cultural_activities": cultural_activities,
        "facilities": facilities,
    }

    parsed_form = None
    rooms: list[RoomInput] = []
    raw_rooms: list[dict] = []
    error = None
    try:
        parsed_form = parse_accommodation_form(form)
        rooms, raw_rooms = parse_room_rows(
            room_row_type, room_row_capacity, room_row_price
        )
    except ValueError as exc:
        error = str(exc)

    if error is None:
        try:
            listing_service.update_accommodation(
                db, provider, listing_id, parsed_form, rooms
            )
        except ListingNotFound:
            raise HTTPException(status_code=404, detail="Listing not found.")
        except ListingError as exc:
            error = str(exc)
        else:
            return RedirectResponse(
                edit_url("accommodation", listing_id), status_code=303
            )

    return render_accommodation_form(
        request, current_user, db, form, raw_rooms, listing=accommodation,
        error=error, status_code=400,
    )


@router.post("/accommodations/{listing_id}/delete")
def accommodation_delete(
    listing_id: int,
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    try:
        image_paths = listing_service.delete_accommodation(db, provider, listing_id)
    except ListingNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")
    for path in image_paths:
        delete_upload(path)
    return RedirectResponse("/provider/", status_code=303)


# ------------------------------- Transport pages -----------------------------


def transport_form_values(service) -> tuple[dict, list[dict]]:
    form = {
        "title": service.title,
        "category_id": str(service.category_id),
        "description": service.description or "",
        "vehicle_type": service.vehicle_type or "",
        "capacity": str(service.capacity) if service.capacity else "",
        "price_min": amount_to_input(service.price_min),
        "price_max": amount_to_input(service.price_max),
        "price_note": service.price_note or "",
        "service_area": service.service_area or "",
        "availability_note": service.availability_note or "",
    }
    routes = [
        {
            "origin_name": route.origin_name,
            "origin_district_id": (
                str(route.origin_district_id) if route.origin_district_id else ""
            ),
            "destination_name": route.destination_name,
            "destination_district_id": (
                str(route.destination_district_id)
                if route.destination_district_id
                else ""
            ),
            "departure_time": (
                route.departure_time.strftime("%H:%M") if route.departure_time else ""
            ),
            "estimated_fare": amount_to_input(route.estimated_fare),
            "duration_hours": amount_to_input(route.duration_hours),
        }
        for route in service.routes
    ]
    return form, routes


def parse_transport_form(raw: dict) -> TransportForm:
    missing = has_required_values(
        raw,
        [
            ("title", "Title is required."),
            ("category_id", "Choose a transportation type."),
        ],
    )
    if missing:
        raise ValueError(missing)
    try:
        return TransportForm(
            title=raw["title"],
            category_id=raw["category_id"],
            description=blank_to_none(raw["description"]),
            vehicle_type=blank_to_none(raw["vehicle_type"]),
            capacity=blank_to_none(raw["capacity"]),
            price_min=blank_to_none(raw["price_min"]),
            price_max=blank_to_none(raw["price_max"]),
            price_note=blank_to_none(raw["price_note"]),
            service_area=blank_to_none(raw["service_area"]),
            availability_note=blank_to_none(raw["availability_note"]),
        )
    except ValidationError as exc:
        raise ValueError(first_error_message(exc))


def parse_route_rows(
    origin_name: list[str],
    origin_district_id: list[str],
    destination_name: list[str],
    destination_district_id: list[str],
    departure_time: list[str],
    estimated_fare: list[str],
    duration_hours: list[str],
) -> tuple[list[RouteInput], list[dict]]:
    """Turn the repeated route row inputs into RouteInput objects."""
    keys = [
        "origin_name",
        "origin_district_id",
        "destination_name",
        "destination_district_id",
        "departure_time",
        "estimated_fare",
        "duration_hours",
    ]
    columns = [
        origin_name,
        origin_district_id,
        destination_name,
        destination_district_id,
        departure_time,
        estimated_fare,
        duration_hours,
    ]
    count = max((len(column) for column in columns), default=0)
    routes: list[RouteInput] = []
    raw_rows: list[dict] = []
    for index in range(count):
        row = {
            key: (
                columns[position][index].strip()
                if index < len(columns[position])
                else ""
            )
            for position, key in enumerate(keys)
        }
        if not any(row.values()):
            continue
        raw_rows.append(row)
        try:
            routes.append(
                RouteInput(
                    origin_name=row["origin_name"],
                    origin_district_id=blank_to_none(row["origin_district_id"]),
                    destination_name=row["destination_name"],
                    destination_district_id=blank_to_none(
                        row["destination_district_id"]
                    ),
                    departure_time=blank_to_none(row["departure_time"]),
                    estimated_fare=blank_to_none(row["estimated_fare"]),
                    duration_hours=blank_to_none(row["duration_hours"]),
                )
            )
        except ValidationError as exc:
            raise ValueError(f"Route row {len(raw_rows)}: {first_error_message(exc)}")
    return routes, raw_rows


def render_transport_form(
    request: Request,
    current_user: User,
    db: Session,
    form: dict,
    routes: list[dict],
    listing=None,
    error: str | None = None,
    image_error: str | None = None,
    status_code: int = 200,
):
    return templates.TemplateResponse(
        request=request,
        name="provider/transport_form.html",
        context={
            "page_title": (
                f"Edit {listing.title}"
                if listing is not None
                else "Add transport service"
            ),
            "current_user": current_user,
            "active_tab": "home",
            "form": form,
            "routes": routes,
            "listing": listing,
            "error": error,
            "image_error": image_error,
            "categories": listing_categories(db, "transport"),
            "images": (
                image_service.list_images(db, "transport", listing.id)
                if listing is not None
                else []
            ),
            "reviews": (
                reviews_for(db, "transport", listing.id)
                if listing is not None
                else []
            ),
            "rating": (
                rating_map(db, "transport", [listing.id]).get(listing.id, (None, 0))[0]
                if listing is not None
                else None
            ),
            "review_count": (
                rating_map(db, "transport", [listing.id]).get(listing.id, (None, 0))[1]
                if listing is not None
                else 0
            ),
            **form_reference_data(db),
        },
        status_code=status_code,
    )


@router.get("/transport/new")
def transport_new_page(
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    form = {
        "title": "",
        "category_id": "",
        "description": "",
        "vehicle_type": "",
        "capacity": "",
        "price_min": "",
        "price_max": "",
        "price_note": "",
        "service_area": "",
        "availability_note": "",
    }
    return render_transport_form(request, current_user, db, form, [])


@router.post("/transport/new")
def transport_create(
    request: Request,
    title: str = Form(""),
    category_id: str = Form(""),
    description: str = Form(""),
    vehicle_type: str = Form(""),
    capacity: str = Form(""),
    price_min: str = Form(""),
    price_max: str = Form(""),
    price_note: str = Form(""),
    service_area: str = Form(""),
    availability_note: str = Form(""),
    route_origin_name: list[str] = Form([]),
    route_origin_district_id: list[str] = Form([]),
    route_destination_name: list[str] = Form([]),
    route_destination_district_id: list[str] = Form([]),
    route_departure_time: list[str] = Form([]),
    route_estimated_fare: list[str] = Form([]),
    route_duration_hours: list[str] = Form([]),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    form = {
        "title": title,
        "category_id": category_id,
        "description": description,
        "vehicle_type": vehicle_type,
        "capacity": capacity,
        "price_min": price_min,
        "price_max": price_max,
        "price_note": price_note,
        "service_area": service_area,
        "availability_note": availability_note,
    }

    parsed_form = None
    routes: list[RouteInput] = []
    raw_routes: list[dict] = []
    error = None
    try:
        parsed_form = parse_transport_form(form)
        routes, raw_routes = parse_route_rows(
            route_origin_name,
            route_origin_district_id,
            route_destination_name,
            route_destination_district_id,
            route_departure_time,
            route_estimated_fare,
            route_duration_hours,
        )
    except ValueError as exc:
        error = str(exc)

    if error is None:
        try:
            service = listing_service.create_transport(db, provider, parsed_form, routes)
        except ListingError as exc:
            error = str(exc)
        else:
            return RedirectResponse(edit_url("transport", service.id), status_code=303)

    return render_transport_form(
        request, current_user, db, form, raw_routes, error=error, status_code=400
    )


@router.get("/transport/{listing_id}/edit")
def transport_edit_page(
    listing_id: int,
    request: Request,
    image_error: str | None = None,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    try:
        service = listing_service.get_own_listing(
            db, provider.id, "transport", listing_id
        )
    except ListingNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")

    form, routes = transport_form_values(service)
    return render_transport_form(
        request, current_user, db, form, routes, listing=service, image_error=image_error
    )


@router.post("/transport/{listing_id}/edit")
def transport_update(
    listing_id: int,
    request: Request,
    title: str = Form(""),
    category_id: str = Form(""),
    description: str = Form(""),
    vehicle_type: str = Form(""),
    capacity: str = Form(""),
    price_min: str = Form(""),
    price_max: str = Form(""),
    price_note: str = Form(""),
    service_area: str = Form(""),
    availability_note: str = Form(""),
    route_origin_name: list[str] = Form([]),
    route_origin_district_id: list[str] = Form([]),
    route_destination_name: list[str] = Form([]),
    route_destination_district_id: list[str] = Form([]),
    route_departure_time: list[str] = Form([]),
    route_estimated_fare: list[str] = Form([]),
    route_duration_hours: list[str] = Form([]),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    try:
        service = listing_service.get_own_listing(
            db, provider.id, "transport", listing_id
        )
    except ListingNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")

    form = {
        "title": title,
        "category_id": category_id,
        "description": description,
        "vehicle_type": vehicle_type,
        "capacity": capacity,
        "price_min": price_min,
        "price_max": price_max,
        "price_note": price_note,
        "service_area": service_area,
        "availability_note": availability_note,
    }

    parsed_form = None
    routes: list[RouteInput] = []
    raw_routes: list[dict] = []
    error = None
    try:
        parsed_form = parse_transport_form(form)
        routes, raw_routes = parse_route_rows(
            route_origin_name,
            route_origin_district_id,
            route_destination_name,
            route_destination_district_id,
            route_departure_time,
            route_estimated_fare,
            route_duration_hours,
        )
    except ValueError as exc:
        error = str(exc)

    if error is None:
        try:
            listing_service.update_transport(
                db, provider, listing_id, parsed_form, routes
            )
        except ListingNotFound:
            raise HTTPException(status_code=404, detail="Listing not found.")
        except ListingError as exc:
            error = str(exc)
        else:
            return RedirectResponse(edit_url("transport", listing_id), status_code=303)

    return render_transport_form(
        request, current_user, db, form, raw_routes, listing=service,
        error=error, status_code=400,
    )


@router.post("/transport/{listing_id}/delete")
def transport_delete(
    listing_id: int,
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    try:
        image_paths = listing_service.delete_transport(db, provider, listing_id)
    except ListingNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")
    for path in image_paths:
        delete_upload(path)
    return RedirectResponse("/provider/", status_code=303)


# ---------------------------- Tourism service pages --------------------------


def tourism_form_values(service) -> dict:
    return {
        "name": service.name,
        "category_id": str(service.category_id),
        "description": service.description or "",
        "price": amount_to_input(service.price),
        "price_unit": service.price_unit or "",
        "service_area": service.service_area or "",
        "availability_note": service.availability_note or "",
    }


def parse_tourism_form(raw: dict) -> TourismForm:
    missing = has_required_values(
        raw,
        [
            ("name", "Service name is required."),
            ("category_id", "Choose a tourism service type."),
        ],
    )
    if missing:
        raise ValueError(missing)
    try:
        return TourismForm(
            name=raw["name"],
            category_id=raw["category_id"],
            description=blank_to_none(raw["description"]),
            price=blank_to_none(raw["price"]),
            price_unit=blank_to_none(raw["price_unit"]),
            service_area=blank_to_none(raw["service_area"]),
            availability_note=blank_to_none(raw["availability_note"]),
        )
    except ValidationError as exc:
        raise ValueError(first_error_message(exc))


def render_tourism_form(
    request: Request,
    current_user: User,
    db: Session,
    form: dict,
    listing=None,
    error: str | None = None,
    image_error: str | None = None,
    status_code: int = 200,
):
    return templates.TemplateResponse(
        request=request,
        name="provider/tourism_form.html",
        context={
            "page_title": (
                f"Edit {listing.name}"
                if listing is not None
                else "Add tourism service"
            ),
            "current_user": current_user,
            "active_tab": "home",
            "form": form,
            "listing": listing,
            "error": error,
            "image_error": image_error,
            "categories": listing_categories(db, "tourism"),
            "images": (
                image_service.list_images(db, "tourism", listing.id)
                if listing is not None
                else []
            ),
            "reviews": (
                reviews_for(db, "tourism", listing.id)
                if listing is not None
                else []
            ),
            "rating": (
                rating_map(db, "tourism", [listing.id]).get(listing.id, (None, 0))[0]
                if listing is not None
                else None
            ),
            "review_count": (
                rating_map(db, "tourism", [listing.id]).get(listing.id, (None, 0))[1]
                if listing is not None
                else 0
            ),
        },
        status_code=status_code,
    )


@router.get("/tourism/new")
def tourism_new_page(
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    form = {
        "name": "",
        "category_id": "",
        "description": "",
        "price": "",
        "price_unit": "",
        "service_area": "",
        "availability_note": "",
    }
    return render_tourism_form(request, current_user, db, form)


@router.post("/tourism/new")
def tourism_create(
    request: Request,
    name: str = Form(""),
    category_id: str = Form(""),
    description: str = Form(""),
    price: str = Form(""),
    price_unit: str = Form(""),
    service_area: str = Form(""),
    availability_note: str = Form(""),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    form = {
        "name": name,
        "category_id": category_id,
        "description": description,
        "price": price,
        "price_unit": price_unit,
        "service_area": service_area,
        "availability_note": availability_note,
    }

    parsed_form = None
    error = None
    try:
        parsed_form = parse_tourism_form(form)
    except ValueError as exc:
        error = str(exc)

    if error is None:
        try:
            service = listing_service.create_tourism(db, provider, parsed_form)
        except ListingError as exc:
            error = str(exc)
        else:
            return RedirectResponse(edit_url("tourism", service.id), status_code=303)

    return render_tourism_form(
        request, current_user, db, form, error=error, status_code=400
    )


@router.get("/tourism/{listing_id}/edit")
def tourism_edit_page(
    listing_id: int,
    request: Request,
    image_error: str | None = None,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    try:
        service = listing_service.get_own_listing(
            db, provider.id, "tourism", listing_id
        )
    except ListingNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")

    return render_tourism_form(
        request, current_user, db, tourism_form_values(service), listing=service,
        image_error=image_error,
    )


@router.post("/tourism/{listing_id}/edit")
def tourism_update(
    listing_id: int,
    request: Request,
    name: str = Form(""),
    category_id: str = Form(""),
    description: str = Form(""),
    price: str = Form(""),
    price_unit: str = Form(""),
    service_area: str = Form(""),
    availability_note: str = Form(""),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    try:
        service = listing_service.get_own_listing(
            db, provider.id, "tourism", listing_id
        )
    except ListingNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")

    form = {
        "name": name,
        "category_id": category_id,
        "description": description,
        "price": price,
        "price_unit": price_unit,
        "service_area": service_area,
        "availability_note": availability_note,
    }

    parsed_form = None
    error = None
    try:
        parsed_form = parse_tourism_form(form)
    except ValueError as exc:
        error = str(exc)

    if error is None:
        try:
            listing_service.update_tourism(db, provider, listing_id, parsed_form)
        except ListingNotFound:
            raise HTTPException(status_code=404, detail="Listing not found.")
        except ListingError as exc:
            error = str(exc)
        else:
            return RedirectResponse(edit_url("tourism", listing_id), status_code=303)

    return render_tourism_form(
        request, current_user, db, form, listing=service, error=error, status_code=400
    )


@router.post("/tourism/{listing_id}/delete")
def tourism_delete(
    listing_id: int,
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    try:
        image_paths = listing_service.delete_tourism(db, provider, listing_id)
    except ListingNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")
    for path in image_paths:
        delete_upload(path)
    return RedirectResponse("/provider/", status_code=303)


# ---------------------------------- Images -----------------------------------


@router.post("/{listing_type}/{listing_id}/images")
def image_upload(
    listing_type: str,
    listing_id: int,
    request: Request,
    file: UploadFile = File(...),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    try:
        listing_service.get_own_listing(db, provider.id, listing_type, listing_id)
    except ListingNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")

    target = edit_url(listing_type, listing_id)
    try:
        image_service.add_image(db, listing_type, listing_id, current_user.id, file)
    except image_service.ImageError as exc:
        return RedirectResponse(
            f"{target}?image_error={quote(str(exc))}", status_code=303
        )
    return RedirectResponse(target, status_code=303)


@router.post("/images/{image_id}/delete")
def image_delete(
    image_id: int,
    request: Request,
    next_url: str = Form("/provider/"),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = provider_guard(request, current_user)
    if guard:
        return guard
    provider, redirect_response = get_approved_provider(db, current_user)
    if redirect_response:
        return redirect_response

    try:
        image_service.delete_image(db, provider, image_id)
    except image_service.ImageError:
        raise HTTPException(status_code=404, detail="Image not found.")
    return RedirectResponse(safe_next_url(next_url), status_code=303)
