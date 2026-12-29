"""Public JSON API for browsing approved listings.

Only approved listings are visible here. Filters run in the database.
"""

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.public import (
    AccommodationDetail,
    AccommodationListResponse,
    TourismDetail,
    TourismListResponse,
    TransportDetail,
    TransportListResponse,
)
from app.services.search import (
    get_public_accommodation,
    get_public_tourism,
    get_public_transport,
    primary_image_map,
    rating_map,
    search_accommodations,
    search_tourism,
    search_transport,
    serialize_accommodation_card,
    serialize_accommodation_detail,
    serialize_tourism_card,
    serialize_tourism_detail,
    serialize_transport_card,
    serialize_transport_detail,
)

router = APIRouter(tags=["Public catalogue"])


@router.get("/accommodations", response_model=AccommodationListResponse)
def list_accommodations(
    q: str = Query("", max_length=100, description="Search name, description, address or district"),
    district_id: int | None = None,
    category_id: int | None = None,
    min_price: Decimal | None = Query(None, ge=0),
    max_price: Decimal | None = Query(None, ge=0),
    min_rating: int | None = Query(None, ge=1, le=5),
    facility: list[str] = Query([], description="Required facility name. Repeat for more."),
    homestay_only: bool = False,
    hotels_only: bool = False,
    sort: str = Query("newest", pattern="^(newest|price_low|rating)$"),
    page: int = Query(1, ge=1),
    per_page: int = Query(9, ge=1, le=24),
    db: Session = Depends(get_db),
):
    """Search approved accommodation and homestays."""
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
        hotels_only=hotels_only,
        sort=sort,
        page=page,
        per_page=per_page,
    )
    ids = [item.id for item in result.items]
    ratings = rating_map(db, "accommodation", ids)
    images = primary_image_map(db, "accommodation", ids)
    return {
        "items": [serialize_accommodation_card(i, ratings, images) for i in result.items],
        "total": result.total,
        "page": result.page,
        "per_page": result.per_page,
        "total_pages": result.total_pages,
    }


@router.get("/accommodations/{listing_id}", response_model=AccommodationDetail)
def accommodation_detail(listing_id: int, db: Session = Depends(get_db)):
    """Details of one approved accommodation."""
    item = get_public_accommodation(db, listing_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Accommodation not found.")
    return serialize_accommodation_detail(db, item)


@router.get("/transport", response_model=TransportListResponse)
def list_transport(
    q: str = Query("", max_length=100, description="Search title, vehicle, service area or provider"),
    origin_district_id: int | None = None,
    destination_district_id: int | None = None,
    category_id: int | None = None,
    min_capacity: int | None = Query(None, ge=1),
    max_price: Decimal | None = Query(None, ge=0),
    provider: str = Query("", max_length=100, description="Provider business name"),
    sort: str = Query("newest", pattern="^(newest|price_low)$"),
    page: int = Query(1, ge=1),
    per_page: int = Query(9, ge=1, le=24),
    db: Session = Depends(get_db),
):
    """Search approved local transportation services."""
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
        per_page=per_page,
    )
    ids = [item.id for item in result.items]
    ratings = rating_map(db, "transport", ids)
    images = primary_image_map(db, "transport", ids)
    return {
        "items": [serialize_transport_card(i, ratings, images) for i in result.items],
        "total": result.total,
        "page": result.page,
        "per_page": result.per_page,
        "total_pages": result.total_pages,
    }


@router.get("/transport/{listing_id}", response_model=TransportDetail)
def transport_detail(listing_id: int, db: Session = Depends(get_db)):
    """Details of one approved transport service."""
    item = get_public_transport(db, listing_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Transport service not found.")
    return serialize_transport_detail(db, item)


@router.get("/tourism-services", response_model=TourismListResponse)
def list_tourism_services(
    q: str = Query("", max_length=100, description="Search name, description, area or provider"),
    category_id: int | None = None,
    district_id: int | None = Query(None, description="Provider district"),
    max_price: Decimal | None = Query(None, ge=0),
    sort: str = Query("newest", pattern="^(newest|price_low)$"),
    page: int = Query(1, ge=1),
    per_page: int = Query(9, ge=1, le=24),
    db: Session = Depends(get_db),
):
    """Search approved tourism services: guides, travel agencies, restaurants."""
    result = search_tourism(
        db,
        q=q,
        category_id=category_id,
        district_id=district_id,
        max_price=max_price,
        sort=sort,
        page=page,
        per_page=per_page,
    )
    ids = [item.id for item in result.items]
    ratings = rating_map(db, "tourism", ids)
    images = primary_image_map(db, "tourism", ids)
    return {
        "items": [serialize_tourism_card(i, ratings, images) for i in result.items],
        "total": result.total,
        "page": result.page,
        "per_page": result.per_page,
        "total_pages": result.total_pages,
    }


@router.get("/tourism-services/{listing_id}", response_model=TourismDetail)
def tourism_detail(listing_id: int, db: Session = Depends(get_db)):
    """Details of one approved tourism service."""
    item = get_public_tourism(db, listing_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Tourism service not found.")
    return serialize_tourism_detail(db, item)
