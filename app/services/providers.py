from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    District,
    Municipality,
    ServiceCategory,
    ServiceProvider,
    User,
)
from app.schemas.provider import ProviderProfileBase


class ProviderProfileError(Exception):
    """Raised when provider profile data is not valid."""


def get_provider_by_user(db: Session, user_id: int) -> ServiceProvider | None:
    return db.scalar(select(ServiceProvider).where(ServiceProvider.user_id == user_id))


def get_root_categories(db: Session) -> list[ServiceCategory]:
    """Main business categories (level 0), for example Accommodation."""
    return list(
        db.scalars(
            select(ServiceCategory)
            .where(
                ServiceCategory.parent_id.is_(None),
                ServiceCategory.is_active.is_(True),
            )
            .order_by(ServiceCategory.sort_order, ServiceCategory.name)
        )
    )


def _validate_references(
    db: Session, data: ProviderProfileBase
) -> tuple[ServiceCategory, District, Municipality | None]:
    """Check that the chosen category, district and municipality fit together."""
    category = db.get(ServiceCategory, data.category_id)
    if category is None or category.parent_id is not None or not category.is_active:
        raise ProviderProfileError("Choose a valid main business category.")

    district = db.get(District, data.district_id)
    if district is None or district.province_id != data.province_id:
        raise ProviderProfileError("Choose a district inside the selected province.")

    municipality = None
    if data.municipality_id is not None:
        municipality = db.get(Municipality, data.municipality_id)
        if municipality is None or municipality.district_id != district.id:
            raise ProviderProfileError(
                "Choose a municipality inside the selected district."
            )
    return category, district, municipality


def create_provider_profile(
    db: Session, user: User, data: ProviderProfileBase
) -> ServiceProvider:
    """Create the business profile. It starts as 'pending' until an admin approves it."""
    if get_provider_by_user(db, user.id) is not None:
        raise ProviderProfileError("You already have a business profile.")

    category, district, municipality = _validate_references(db, data)
    provider = ServiceProvider(
        user_id=user.id,
        business_name=data.business_name,
        category_id=category.id,
        description=data.description,
        contact_email=data.contact_email,
        contact_phone=data.contact_phone,
        address=data.address,
        province_id=district.province_id,
        district_id=district.id,
        municipality_id=municipality.id if municipality else None,
        approval_status="pending",
    )
    db.add(provider)
    db.commit()
    db.refresh(provider)
    return provider


def update_provider_profile(
    db: Session, provider: ServiceProvider, data: ProviderProfileBase
) -> ServiceProvider:
    """Update the profile. A rejected profile goes back to 'pending' after a fix."""
    category, district, municipality = _validate_references(db, data)
    provider.business_name = data.business_name
    provider.category_id = category.id
    provider.description = data.description
    provider.contact_email = data.contact_email
    provider.contact_phone = data.contact_phone
    provider.address = data.address
    provider.province_id = district.province_id
    provider.district_id = district.id
    provider.municipality_id = municipality.id if municipality else None

    if provider.approval_status == "rejected":
        provider.approval_status = "pending"
        provider.approved_at = None

    db.commit()
    db.refresh(provider)
    return provider


def serialize_provider(provider: ServiceProvider) -> dict:
    """Flat dictionary for the JSON API response."""
    return {
        "id": provider.id,
        "user_id": provider.user_id,
        "business_name": provider.business_name,
        "category_id": provider.category_id,
        "category_name": provider.category.name,
        "description": provider.description,
        "contact_email": provider.contact_email,
        "contact_phone": provider.contact_phone,
        "address": provider.address,
        "province_id": provider.province_id,
        "province_name": provider.province.name,
        "district_id": provider.district_id,
        "district_name": provider.district.name,
        "municipality_id": provider.municipality_id,
        "municipality_name": (
            provider.municipality.name if provider.municipality else None
        ),
        "approval_status": provider.approval_status,
        "approved_at": provider.approved_at,
    }
