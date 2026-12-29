from decimal import Decimal

from pydantic import BaseModel


class RatingInfo(BaseModel):
    average: float | None = None
    count: int = 0


class ProviderContact(BaseModel):
    id: int
    business_name: str
    contact_email: str
    contact_phone: str
    address: str | None = None


class ImageInfo(BaseModel):
    file_path: str
    caption: str | None = None
    is_primary: bool = False


class AccommodationCard(BaseModel):
    id: int
    name: str
    category: str
    district: str
    municipality: str | None = None
    price_min: Decimal | None = None
    price_max: Decimal | None = None
    rating: RatingInfo
    primary_image: str | None = None
    is_homestay: bool


class AccommodationListResponse(BaseModel):
    items: list[AccommodationCard]
    total: int
    page: int
    per_page: int
    total_pages: int


class RoomInfo(BaseModel):
    room_type: str
    capacity: int
    price_per_night: Decimal


class AccommodationDetail(AccommodationCard):
    description: str | None
    address: str | None
    availability_note: str | None
    destination: str | None
    facilities: list[str]
    rooms: list[RoomInfo]
    host_name: str | None
    room_capacity: int | None
    meals_available: str | None
    cultural_activities: str | None
    provider: ProviderContact
    images: list[ImageInfo]


class TransportCard(BaseModel):
    id: int
    title: str
    category: str
    vehicle_type: str | None
    capacity: int | None
    price_min: Decimal | None
    price_max: Decimal | None
    price_note: str | None
    service_area: str | None
    provider_name: str
    provider_district: str
    rating: RatingInfo
    primary_image: str | None


class TransportListResponse(BaseModel):
    items: list[TransportCard]
    total: int
    page: int
    per_page: int
    total_pages: int


class RouteInfo(BaseModel):
    origin_name: str
    origin_district: str | None
    destination_name: str
    destination_district: str | None
    departure_time: str | None
    estimated_fare: Decimal | None
    duration_hours: Decimal | None


class TransportDetail(TransportCard):
    description: str | None
    availability_note: str | None
    routes: list[RouteInfo]
    provider: ProviderContact
    images: list[ImageInfo]


class TourismCard(BaseModel):
    id: int
    name: str
    category: str
    service_area: str | None
    price: Decimal | None
    price_unit: str | None
    provider_name: str
    district: str
    rating: RatingInfo
    primary_image: str | None


class TourismListResponse(BaseModel):
    items: list[TourismCard]
    total: int
    page: int
    per_page: int
    total_pages: int


class TourismDetail(TourismCard):
    description: str | None
    availability_note: str | None
    provider: ProviderContact
    images: list[ImageInfo]
