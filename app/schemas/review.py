from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ReviewCreate(BaseModel):
    """Form data from a tourist review."""

    listing_type: Literal["accommodation", "transport", "tourism"]
    listing_id: int
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None
