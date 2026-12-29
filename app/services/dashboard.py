"""Statistics for the provider dashboard and the administrator dashboard.

Every number comes from real database rows.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Accommodation,
    District,
    Enquiry,
    Review,
    ServiceProvider,
    TourismService,
    TransportService,
    User,
)


def count_rows(db: Session, model, *conditions) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*conditions)) or 0


def percent_bars(pairs: list[tuple[str, int]]) -> list[dict]:
    """Turn (label, count) pairs into bar data. Bar width is relative to the largest value."""
    largest = max((count for _, count in pairs), default=0)
    return [
        {
            "label": label,
            "count": count,
            "percent": round(count / largest * 100) if largest else 0,
        }
        for label, count in pairs
    ]


def provider_stats(db: Session, provider_id: int) -> dict:
    """Numbers for the logged-in provider dashboard."""
    accommodations = list(
        db.scalars(select(Accommodation).where(Accommodation.provider_id == provider_id))
    )
    transport_services = list(
        db.scalars(
            select(TransportService).where(TransportService.provider_id == provider_id)
        )
    )
    tourism_services = list(
        db.scalars(
            select(TourismService).where(TourismService.provider_id == provider_id)
        )
    )
    all_listings = accommodations + transport_services + tourism_services

    average_rating = db.scalar(
        select(func.avg(Review.rating)).where(
            Review.provider_id == provider_id,
            Review.moderation_status == "published",
        )
    )
    review_count = count_rows(
        db,
        Review,
        Review.provider_id == provider_id,
        Review.moderation_status == "published",
    )
    recent_enquiries = list(
        db.scalars(
            select(Enquiry)
            .where(Enquiry.provider_id == provider_id)
            .order_by(Enquiry.created_at.desc(), Enquiry.id.desc())
            .limit(5)
        )
    )

    return {
        "total_listings": len(all_listings),
        "pending_listings": sum(1 for item in all_listings if item.status == "pending"),
        "approved_listings": sum(1 for item in all_listings if item.status == "approved"),
        "total_enquiries": count_rows(db, Enquiry, Enquiry.provider_id == provider_id),
        "pending_enquiries": count_rows(
            db,
            Enquiry,
            Enquiry.provider_id == provider_id,
            Enquiry.status == "pending",
        ),
        "average_rating": round(float(average_rating), 2) if average_rating is not None else None,
        "review_count": review_count,
        "recent_enquiries": recent_enquiries,
    }


def admin_stats(db: Session) -> dict:
    """Numbers and chart data for the administrator dashboard."""
    total_users = count_rows(db, User)
    tourists = count_rows(db, User, User.role == "tourist")
    provider_users = count_rows(db, User, User.role == "provider")

    total_providers = count_rows(db, ServiceProvider)
    pending_providers = count_rows(
        db, ServiceProvider, ServiceProvider.approval_status == "pending"
    )
    approved_providers = count_rows(
        db, ServiceProvider, ServiceProvider.approval_status == "approved"
    )
    rejected_providers = count_rows(
        db, ServiceProvider, ServiceProvider.approval_status == "rejected"
    )

    accommodations = count_rows(db, Accommodation)
    transport_services = count_rows(db, TransportService)
    tourism_services = count_rows(db, TourismService)
    total_listings = accommodations + transport_services + tourism_services

    pending_listings = (
        count_rows(db, Accommodation, Accommodation.status == "pending")
        + count_rows(db, TransportService, TransportService.status == "pending")
        + count_rows(db, TourismService, TourismService.status == "pending")
    )
    approved_listings = (
        count_rows(db, Accommodation, Accommodation.status == "approved")
        + count_rows(db, TransportService, TransportService.status == "approved")
        + count_rows(db, TourismService, TourismService.status == "approved")
    )

    total_enquiries = count_rows(db, Enquiry)
    pending_enquiries = count_rows(db, Enquiry, Enquiry.status == "pending")

    total_reviews = count_rows(db, Review)
    hidden_reviews = count_rows(db, Review, Review.moderation_status == "hidden")

    recent_enquiries = list(
        db.scalars(
            select(Enquiry)
            .order_by(Enquiry.created_at.desc(), Enquiry.id.desc())
            .limit(5)
        )
    )

    # Accommodation count per district, top five districts.
    district_rows = db.execute(
        select(District.name, func.count(Accommodation.id))
        .join(Accommodation, Accommodation.district_id == District.id)
        .group_by(District.name)
        .order_by(func.count(Accommodation.id).desc(), District.name.asc())
        .limit(5)
    ).all()

    return {
        "total_users": total_users,
        "tourists": tourists,
        "provider_users": provider_users,
        "total_providers": total_providers,
        "pending_providers": pending_providers,
        "approved_providers": approved_providers,
        "rejected_providers": rejected_providers,
        "total_listings": total_listings,
        "accommodations": accommodations,
        "transport_services": transport_services,
        "tourism_services": tourism_services,
        "pending_listings": pending_listings,
        "approved_listings": approved_listings,
        "total_enquiries": total_enquiries,
        "pending_enquiries": pending_enquiries,
        "total_reviews": total_reviews,
        "hidden_reviews": hidden_reviews,
        "recent_enquiries": recent_enquiries,
        "listing_type_bars": percent_bars(
            [
                ("Accommodation", accommodations),
                ("Transportation", transport_services),
                ("Tourism services", tourism_services),
            ]
        ),
        "district_bars": percent_bars([(row[0], row[1]) for row in district_rows]),
        "provider_status_bars": percent_bars(
            [
                ("Approved", approved_providers),
                ("Pending", pending_providers),
                ("Rejected", rejected_providers),
            ]
        ),
    }
