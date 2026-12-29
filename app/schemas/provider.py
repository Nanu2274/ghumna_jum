import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.auth import EMAIL_PATTERN

PHONE_PATTERN = re.compile(r"^[0-9+\-\s()]{7,30}$")


class ProviderProfileBase(BaseModel):
    """Fields shared by the create and update requests."""

    business_name: str = Field(min_length=2, max_length=150)
    # Main business category (a top-level category such as Accommodation).
    category_id: int
    description: str | None = Field(default=None, max_length=3000)
    contact_email: str = Field(max_length=255)
    contact_phone: str = Field(max_length=30)
    address: str | None = Field(default=None, max_length=255)
    province_id: int
    district_id: int
    municipality_id: int | None = None

    @field_validator("business_name")
    @classmethod
    def clean_business_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Business name is too short.")
        return cleaned

    @field_validator("contact_email")
    @classmethod
    def clean_contact_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not EMAIL_PATTERN.match(cleaned):
            raise ValueError("Enter a valid contact email address.")
        return cleaned

    @field_validator("contact_phone")
    @classmethod
    def clean_contact_phone(cls, value: str) -> str:
        cleaned = value.strip()
        if not PHONE_PATTERN.match(cleaned):
            raise ValueError("Enter a valid contact phone number.")
        return cleaned

    @field_validator("description", "address")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ProviderProfileCreate(ProviderProfileBase):
    pass


class ProviderProfileUpdate(ProviderProfileBase):
    pass


class ProviderProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    business_name: str
    category_id: int
    category_name: str
    description: str | None
    contact_email: str
    contact_phone: str
    address: str | None
    province_id: int
    province_name: str
    district_id: int
    district_name: str
    municipality_id: int | None
    municipality_name: str | None
    approval_status: str
    approved_at: datetime | None
