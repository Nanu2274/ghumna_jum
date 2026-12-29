"""Public discovery pages: list, search, filters and detail pages.

Only approved listings are visible. All filters run in the database through
app/services/search.py.
"""

from decimal import Decimal
from urllib.parse import quote_plus, urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_optional_user
from app.models import (
    Accommodation,
    AccommodationFacility,
    District,
    ServiceCategory,
    User,
)
from app.services import favourites as favourite_service
from app.services import reviews as review_service
from app.services.search import (
    accommodation_cards,
    get_public_accommodation,
    get_public_tourism,
    get_public_transport,
    images_for,
    price_range_text,
    rating_map,
    reviews_for,
    search_accommodations,
    search_tourism,
    search_transport,
    single_price_text,
    tourism_cards,
    transport_cards,
)
from app.templating import templates

router = APIRouter(tags=["Public pages"])

PER_PAGE = 9


def keep_query(params: dict) -> str:
    """Build a query string without empty values, for pagination links."""
    pairs: list[tuple[str, str]] = []
    for key, value in params.items():
        if value is None or value == "" or value == []:
            continue
        if isinstance(value, (list, tuple)):
            pairs.extend((key, str(item)) for item in value)
        else:
            pairs.append((key, str(value)))
    return urlencode(pairs)


def public_categories(db: Session, group_name: str) -> list[ServiceCategory]:
    """Active level-1 categories of one group, for filter dropdowns."""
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


def all_districts(db: Session) -> list[District]:
    return list(db.scalars(select(District).order_by(District.name)))


def facility_options(db: Session) -> list[str]:
    """Facility names that exist on at least one approved accommodation."""
    names = db.scalars(
        select(AccommodationFacility.name)
        .join(Accommodation, AccommodationFacility.accommodation_id == Accommodation.id)
        .where(Accommodation.status == "approved")
    )
    return sorted({name for name in names})


def viewer_context(
    db: Session,
    current_user: User | None,
    listing_type: str,
    listing_id: int,
    request: Request,
    enquiry: str | None,
    enquiry_error: str | None,
    review: str | None,
    review_error: str | None,
) -> dict:
    """Extra data for a detail page: favourite state, own review and alerts."""
    is_favourite = False
    user_review = None
    if current_user is not None and current_user.role == "tourist":
        is_favourite = favourite_service.is_favourite(
            db, current_user.id, listing_type, listing_id
        )
        user_review = review_service.get_user_review(
            db, current_user.id, listing_type, listing_id
        )
    return {
        "listing_type": listing_type,
        "next_url": request.url.path,
        "is_favourite": is_favourite,
        "user_review": user_review,
        "enquiry_sent": enquiry == "sent",
        "enquiry_error": (enquiry_error or "")[:300] or None,
        "review_saved": review == "ok",
        "review_error": (review_error or "")[:300] or None,
    }


# ------------------------------- Accommodation -------------------------------


def render_accommodation_list(
    request: Request,
    db: Session,
    current_user: User | None,
    *,
    heading: str,
    action_url: str,
    homestay_only: bool,
    q: str,
    district_id: int | None,
    category_id: int | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    min_rating: int | None,
    facility: list[str],
    sort: str,
    page: int,
):
    result = search_accommodations(
        db,
        q=q,
        district_id=district_id,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        facilities=facility,
        homestay_only=homestay_only,
        sort=sort,
        page=page,
        per_page=PER_PAGE,
    )
    base_query = keep_query(
        {
            "q": q.strip(),
            "district_id": district_id,
            "category_id": category_id,
            "min_price": str(min_price) if min_price is not None else "",
            "max_price": str(max_price) if max_price is not None else "",
            "min_rating": min_rating,
            "facility": facility,
            "sort": "" if sort == "newest" else sort,
        }
    )
    return templates.TemplateResponse(
        request=request,
        name="public/accommodations.html",
        context={
            "page_title": heading,
            "current_user": current_user,
            "heading": heading,
            "action_url": action_url,
            "homestay_only": homestay_only,
            "cards": accommodation_cards(db, result.items),
            "result": result,
            "base_query": base_query,
            "categories": public_categories(db, "accommodation"),
            "districts": all_districts(db),
            "facility_options": facility_options(db),
            "filters": {
                "q": q,
                "district_id": district_id,
                "category_id": category_id,
                "min_price": str(min_price) if min_price is not None else "",
                "max_price": str(max_price) if max_price is not None else "",
                "min_rating": min_rating,
                "facility": facility,
                "sort": sort,
            },
        },
    )


@router.get("/accommodations")
def accommodations_page(
    request: Request,
    q: str = Query("", max_length=100),
    district_id: int | None = None,
    category_id: int | None = None,
    min_price: Decimal | None = Query(None, ge=0),
    max_price: Decimal | None = Query(None, ge=0),
    min_rating: int | None = Query(None, ge=1, le=5),
    facility: list[str] = Query([]),
    sort: str = Query("newest", pattern="^(newest|price_low|rating)$"),
    page: int = Query(1, ge=1),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Find accommodation and homestays with filters."""
    return render_accommodation_list(
        request,
        db,
        current_user,
        heading="Accommodation in Koshi Province",
        action_url="/accommodations",
        homestay_only=False,
        q=q,
        district_id=district_id,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        facility=facility,
        sort=sort,
        page=page,
    )


@router.get("/homestays")
def homestays_page(
    request: Request,
    q: str = Query("", max_length=100),
    district_id: int | None = None,
    min_price: Decimal | None = Query(None, ge=0),
    max_price: Decimal | None = Query(None, ge=0),
    min_rating: int | None = Query(None, ge=1, le=5),
    facility: list[str] = Query([]),
    sort: str = Query("newest", pattern="^(newest|price_low|rating)$"),
    page: int = Query(1, ge=1),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Local and community homestays only."""
    return render_accommodation_list(
        request,
        db,
        current_user,
        heading="Local and community homestays",
        action_url="/homestays",
        homestay_only=True,
        q=q,
        district_id=district_id,
        category_id=None,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        facility=facility,
        sort=sort,
        page=page,
    )


@router.get("/accommodations/{listing_id}")
def accommodation_detail_page(
    listing_id: int,
    request: Request,
    enquiry: str | None = None,
    enquiry_error: str | None = None,
    review: str | None = None,
    review_error: str | None = None,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    item = get_public_accommodation(db, listing_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Accommodation not found.")

    average, count = rating_map(db, "accommodation", [item.id]).get(item.id, (None, 0))
    return templates.TemplateResponse(
        request=request,
        name="public/accommodation_detail.html",
        context={
            "page_title": item.name,
            "current_user": current_user,
            "item": item,
            "rating": average,
            "review_count": count,
            "images": images_for(db, "accommodation", item.id),
            "reviews": reviews_for(db, "accommodation", item.id),
            "price_text": price_range_text(item.price_min, item.price_max, "per night"),
            "is_homestay": item.category.slug in ("local-homestay", "community-homestay"),
            **viewer_context(
                db, current_user, "accommodation", item.id, request,
                enquiry, enquiry_error, review, review_error,
            ),
        },
    )


# --------------------------------- Transport ---------------------------------


@router.get("/transport")
def transport_page(
    request: Request,
    q: str = Query("", max_length=100),
    origin_district_id: int | None = None,
    destination_district_id: int | None = None,
    category_id: int | None = None,
    min_capacity: int | None = Query(None, ge=1),
    max_price: Decimal | None = Query(None, ge=0),
    provider: str = Query("", max_length=100),
    sort: str = Query("newest", pattern="^(newest|price_low)$"),
    page: int = Query(1, ge=1),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Find local buses, taxis, jeeps, rentals and airport pickup."""
    result = search_transport(
        db,
        q=q,
        origin_district_id=origin_district_id,
        destination_district_id=destination_district_id,
        category_id=category_id,
        min_capacity=min_capacity,
        max_price=max_price,
        provider=provider,
        sort=sort,
        page=page,
        per_page=PER_PAGE,
    )
    base_query = keep_query(
        {
            "q": q.strip(),
            "origin_district_id": origin_district_id,
            "destination_district_id": destination_district_id,
            "category_id": category_id,
            "min_capacity": min_capacity,
            "max_price": str(max_price) if max_price is not None else "",
            "provider": provider.strip(),
            "sort": "" if sort == "newest" else sort,
        }
    )
    return templates.TemplateResponse(
        request=request,
        name="public/transport_list.html",
        context={
            "page_title": "Local transportation",
            "current_user": current_user,
            "cards": transport_cards(db, result.items),
            "result": result,
            "base_query": base_query,
            "districts": all_districts(db),
            "categories": public_categories(db, "transport"),
            "filters": {
                "q": q,
                "origin_district_id": origin_district_id,
                "destination_district_id": destination_district_id,
                "category_id": category_id,
                "min_capacity": min_capacity if min_capacity is not None else "",
                "max_price": str(max_price) if max_price is not None else "",
                "provider": provider,
                "sort": sort,
            },
        },
    )


@router.get("/transport/{listing_id}")
def transport_detail_page(
    listing_id: int,
    request: Request,
    enquiry: str | None = None,
    enquiry_error: str | None = None,
    review: str | None = None,
    review_error: str | None = None,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    item = get_public_transport(db, listing_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Transport service not found.")

    average, count = rating_map(db, "transport", [item.id]).get(item.id, (None, 0))
    return templates.TemplateResponse(
        request=request,
        name="public/transport_detail.html",
        context={
            "page_title": item.title,
            "current_user": current_user,
            "item": item,
            "rating": average,
            "review_count": count,
            "images": images_for(db, "transport", item.id),
            "reviews": reviews_for(db, "transport", item.id),
            "price_text": price_range_text(item.price_min, item.price_max, item.price_note or ""),
            **viewer_context(
                db, current_user, "transport", item.id, request,
                enquiry, enquiry_error, review, review_error,
            ),
        },
    )


# ------------------------------ Tourism services -----------------------------


@router.get("/tourism-services")
def tourism_page(
    request: Request,
    q: str = Query("", max_length=100),
    category_id: int | None = None,
    district_id: int | None = None,
    max_price: Decimal | None = Query(None, ge=0),
    sort: str = Query("newest", pattern="^(newest|price_low)$"),
    page: int = Query(1, ge=1),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Find tour guides, trekking guides, travel agencies and restaurants."""
    result = search_tourism(
        db,
        q=q,
        category_id=category_id,
        district_id=district_id,
        max_price=max_price,
        sort=sort,
        page=page,
        per_page=PER_PAGE,
    )
    base_query = keep_query(
        {
            "q": q.strip(),
            "category_id": category_id,
            "district_id": district_id,
            "max_price": str(max_price) if max_price is not None else "",
            "sort": "" if sort == "newest" else sort,
        }
    )
    return templates.TemplateResponse(
        request=request,
        name="public/tourism_list.html",
        context={
            "page_title": "Tourism services",
            "current_user": current_user,
            "cards": tourism_cards(db, result.items),
            "result": result,
            "base_query": base_query,
            "districts": all_districts(db),
            "categories": public_categories(db, "tourism"),
            "filters": {
                "q": q,
                "category_id": category_id,
                "district_id": district_id,
                "max_price": str(max_price) if max_price is not None else "",
                "sort": sort,
            },
        },
    )


@router.get("/tourism-services/{listing_id}")
def tourism_detail_page(
    listing_id: int,
    request: Request,
    enquiry: str | None = None,
    enquiry_error: str | None = None,
    review: str | None = None,
    review_error: str | None = None,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    item = get_public_tourism(db, listing_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Tourism service not found.")

    average, count = rating_map(db, "tourism", [item.id]).get(item.id, (None, 0))
    return templates.TemplateResponse(
        request=request,
        name="public/tourism_detail.html",
        context={
            "page_title": item.name,
            "current_user": current_user,
            "item": item,
            "rating": average,
            "review_count": count,
            "images": images_for(db, "tourism", item.id),
            "reviews": reviews_for(db, "tourism", item.id),
            "price_text": single_price_text(item.price, item.price_unit),
            **viewer_context(
                db, current_user, "tourism", item.id, request,
                enquiry, enquiry_error, review, review_error,
            ),
        },
    )


# ------------------------------ Cross-type search ------------------------------


@router.get("/search")
def search_page(
    request: Request,
    q: str = Query("", max_length=100),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Search all listing types at once, with a short preview for each type."""
    query_text = q.strip()
    accommodation_results = []
    transport_results = []
    tourism_results = []
    totals = {"accommodation": 0, "transport": 0, "tourism": 0}

    if query_text:
        accommodation_page = search_accommodations(db, q=query_text, per_page=6)
        transport_page_result = search_transport(db, q=query_text, per_page=6)
        tourism_page_result = search_tourism(db, q=query_text, per_page=6)

        accommodation_results = accommodation_cards(db, accommodation_page.items)
        transport_results = transport_cards(db, transport_page_result.items)
        tourism_results = tourism_cards(db, tourism_page_result.items)
        totals = {
            "accommodation": accommodation_page.total,
            "transport": transport_page_result.total,
            "tourism": tourism_page_result.total,
        }

    return templates.TemplateResponse(
        request=request,
        name="public/search.html",
        context={
            "page_title": "Search",
            "current_user": current_user,
            "query": query_text,
            "q_param": quote_plus(query_text),
            "accommodation_cards": accommodation_results,
            "transport_cards": transport_results,
            "tourism_cards": tourism_results,
            "totals": totals,
            "total_found": sum(totals.values()),
        },
    )
