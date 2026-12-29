from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_optional_user
from app.models import User
from app.schemas.review import ReviewCreate
from app.services.reviews import (
    ReviewError,
    ReviewListingNotFound,
    create_review,
)
from app.utils.forms import blank_to_none, first_error_message, safe_next_url, with_query

router = APIRouter(tags=["Reviews"])


@router.post("/reviews")
def review_create(
    request: Request,
    listing_type: str = Form(""),
    listing_id: int = Form(0),
    rating: str = Form(""),
    comment: str = Form(""),
    next_url: str = Form("/"),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Submit a review for one listing, then go back to that page."""
    target = safe_next_url(next_url)
    if current_user is None:
        return RedirectResponse(
            f"/login?next={quote(target, safe='/')}", status_code=303
        )
    if current_user.role != "tourist":
        raise HTTPException(
            status_code=403, detail="Only tourist accounts can write reviews."
        )

    try:
        payload = ReviewCreate(
            listing_type=listing_type,
            listing_id=listing_id,
            rating=rating,
            comment=blank_to_none(comment),
        )
    except ValidationError as exc:
        return RedirectResponse(
            with_query(target, f"review_error={quote(first_error_message(exc))}#reviews"),
            status_code=303,
        )

    try:
        create_review(
            db,
            current_user,
            payload.listing_type,
            payload.listing_id,
            payload.rating,
            payload.comment,
        )
    except ReviewListingNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")
    except ReviewError as exc:
        return RedirectResponse(
            with_query(target, f"review_error={quote(str(exc))}#reviews"),
            status_code=303,
        )

    return RedirectResponse(with_query(target, "review=ok#reviews"), status_code=303)
