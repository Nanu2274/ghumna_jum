from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_optional_user
from app.models import (
    Accommodation,
    Destination,
    ServiceCategory,
    TourismService,
    TransportService,
    User,
)
from app.services.search import (
    HOMESTAY_SLUGS,
    HOTEL_SLUGS,
    accommodation_cards,
    tourism_cards,
    transport_cards,
)
from app.templating import templates

router = APIRouter(tags=["Homepage"])


@router.get("/", include_in_schema=False)
def home_page(
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Homepage: search box, featured destinations, popular listings and categories."""
    destinations = list(
        db.scalars(
            select(Destination)
            .order_by(Destination.is_featured.desc(), Destination.name)
            .limit(6)
        )
    )

    hotels = list(
        db.scalars(
            select(Accommodation)
            .where(
                Accommodation.status == "approved",
                Accommodation.category.has(ServiceCategory.slug.in_(HOTEL_SLUGS)),
            )
            .order_by(Accommodation.is_featured.desc(), Accommodation.created_at.desc())
            .limit(3)
        )
    )
    homestays = list(
        db.scalars(
            select(Accommodation)
            .where(
                Accommodation.status == "approved",
                Accommodation.category.has(ServiceCategory.slug.in_(HOMESTAY_SLUGS)),
            )
            .order_by(Accommodation.is_featured.desc(), Accommodation.created_at.desc())
            .limit(3)
        )
    )
    transport_services = list(
        db.scalars(
            select(TransportService)
            .where(TransportService.status == "approved")
            .order_by(
                TransportService.is_featured.desc(), TransportService.created_at.desc()
            )
            .limit(3)
        )
    )
    tourism_services = list(
        db.scalars(
            select(TourismService)
            .where(TourismService.status == "approved")
            .order_by(
                TourismService.is_featured.desc(), TourismService.created_at.desc()
            )
            .limit(3)
        )
    )

    # Root categories with their child types, for the "categories" section.
    category_groups = []
    roots = list(
        db.scalars(
            select(ServiceCategory)
            .where(
                ServiceCategory.parent_id.is_(None),
                ServiceCategory.is_active.is_(True),
            )
            .order_by(ServiceCategory.sort_order, ServiceCategory.name)
        )
    )
    for root in roots:
        children = list(
            db.scalars(
                select(ServiceCategory)
                .where(
                    ServiceCategory.parent_id == root.id,
                    ServiceCategory.is_active.is_(True),
                )
                .order_by(ServiceCategory.sort_order, ServiceCategory.name)
            )
        )
        category_groups.append({"root": root, "children": children})

    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={
            "page_title": "Find local tourism services in Nepal",
            "current_user": current_user,
            "destinations": destinations,
            "hotel_cards": accommodation_cards(db, hotels),
            "homestay_cards": accommodation_cards(db, homestays),
            "transport_cards": transport_cards(db, transport_services),
            "tourism_cards": tourism_cards(db, tourism_services),
            "category_groups": category_groups,
        },
    )
