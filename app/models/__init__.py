"""Import every model here so SQLAlchemy registers all tables in one place."""

from app.models.accommodation import (
    Accommodation,
    AccommodationFacility,
    AccommodationRoom,
)
from app.models.category import ServiceCategory
from app.models.enquiry import Enquiry
from app.models.favourite import Favourite
from app.models.geography import Destination, District, Municipality, Province
from app.models.image import ServiceImage
from app.models.provider import ProviderApproval, ServiceProvider
from app.models.review import Review
from app.models.tourism import TourismService
from app.models.transport import TransportRoute, TransportService
from app.models.user import User, UserProfile

__all__ = [
    "Accommodation",
    "AccommodationFacility",
    "AccommodationRoom",
    "Destination",
    "District",
    "Enquiry",
    "Favourite",
    "Municipality",
    "ProviderApproval",
    "Province",
    "Review",
    "ServiceCategory",
    "ServiceImage",
    "ServiceProvider",
    "TourismService",
    "TransportRoute",
    "TransportService",
    "User",
    "UserProfile",
]
