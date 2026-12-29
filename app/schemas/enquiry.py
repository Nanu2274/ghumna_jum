from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class EnquiryCreate(BaseModel):
    """Form data from a tourist enquiry."""

    listing_type: Literal["accommodation", "transport", "tourism"]
    listing_id: int
    message: str = Field(min_length=10, max_length=1000)
    preferred_date: date | None = None
    number_of_people: int | None = Field(default=None, ge=1, le=100)

    @field_validator("message")
    @classmethod
    def clean_message(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Message must be at least 10 characters.")
        return cleaned


class EnquiryReply(BaseModel):
    """Provider reply to an enquiry."""

    response: str = Field(min_length=2, max_length=1000)
    status: Literal["responded", "accepted", "rejected", "closed"] = "responded"

    @field_validator("response")
    @classmethod
    def clean_response(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Reply message is too short.")
        return cleaned
