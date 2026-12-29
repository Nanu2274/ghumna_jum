from datetime import time
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator, model_validator

# Upper limit for prices in NPR, to catch typos such as extra zeros.
MAX_PRICE = Decimal("10000000")


def clean_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class RoomInput(BaseModel):
    room_type: str = Field(min_length=1, max_length=100)
    capacity: int = Field(ge=1, le=50)
    price_per_night: Decimal = Field(ge=0, le=MAX_PRICE)

    @field_validator("room_type")
    @classmethod
    def clean_room_type(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Room type is required.")
        return cleaned


class RouteInput(BaseModel):
    origin_name: str = Field(min_length=1, max_length=120)
    origin_district_id: int | None = None
    destination_name: str = Field(min_length=1, max_length=120)
    destination_district_id: int | None = None
    departure_time: time | None = None
    estimated_fare: Decimal | None = Field(default=None, ge=0, le=MAX_PRICE)
    duration_hours: Decimal | None = Field(default=None, ge=0, le=500)

    @field_validator("origin_name", "destination_name")
    @classmethod
    def clean_place_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Origin and destination are required.")
        return cleaned


class AccommodationForm(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    category_id: int
    description: str | None = Field(default=None, max_length=3000)
    address: str | None = Field(default=None, max_length=255)
    district_id: int
    municipality_id: int | None = None
    destination_id: int | None = None
    price_min: Decimal | None = Field(default=None, ge=0, le=MAX_PRICE)
    price_max: Decimal | None = Field(default=None, ge=0, le=MAX_PRICE)
    availability_note: str | None = Field(default=None, max_length=1000)
    host_name: str | None = Field(default=None, max_length=120)
    room_capacity: int | None = Field(default=None, ge=1, le=500)
    meals_available: str | None = Field(default=None, max_length=1000)
    cultural_activities: str | None = Field(default=None, max_length=1000)
    # Comma-separated text from the form, for example "Wi-Fi, Hot water".
    facilities: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Name is too short.")
        return cleaned

    @field_validator(
        "description",
        "address",
        "availability_note",
        "host_name",
        "meals_available",
        "cultural_activities",
        "facilities",
    )
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @model_validator(mode="after")
    def check_price_range(self):
        if (
            self.price_min is not None
            and self.price_max is not None
            and self.price_max < self.price_min
        ):
            raise ValueError("Maximum price must be more than or equal to minimum price.")
        return self


class TransportForm(BaseModel):
    title: str = Field(min_length=2, max_length=150)
    category_id: int
    description: str | None = Field(default=None, max_length=3000)
    vehicle_type: str | None = Field(default=None, max_length=100)
    capacity: int | None = Field(default=None, ge=1, le=100)
    price_min: Decimal | None = Field(default=None, ge=0, le=MAX_PRICE)
    price_max: Decimal | None = Field(default=None, ge=0, le=MAX_PRICE)
    price_note: str | None = Field(default=None, max_length=60)
    service_area: str | None = Field(default=None, max_length=255)
    availability_note: str | None = Field(default=None, max_length=1000)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Title is too short.")
        return cleaned

    @field_validator(
        "description",
        "vehicle_type",
        "price_note",
        "service_area",
        "availability_note",
    )
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @model_validator(mode="after")
    def check_price_range(self):
        if (
            self.price_min is not None
            and self.price_max is not None
            and self.price_max < self.price_min
        ):
            raise ValueError("Maximum price must be more than or equal to minimum price.")
        return self


class TourismForm(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    category_id: int
    description: str | None = Field(default=None, max_length=3000)
    price: Decimal | None = Field(default=None, ge=0, le=MAX_PRICE)
    price_unit: str | None = Field(default=None, max_length=60)
    service_area: str | None = Field(default=None, max_length=255)
    availability_note: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Name is too short.")
        return cleaned

    @field_validator("description", "price_unit", "service_area", "availability_note")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)
