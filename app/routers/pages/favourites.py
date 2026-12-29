from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_optional_user, tourist_guard
from app.models import User
from app.services.favourites import (
    FavouriteNotFound,
    list_favourite_cards,
    toggle_favourite,
)
from app.templating import templates
from app.utils.forms import safe_next_url

router = APIRouter(tags=["Favourites"])

LISTING_TYPES = ("accommodation", "transport", "tourism")


@router.post("/favourites/toggle")
def favourite_toggle(
    request: Request,
    listing_type: str = Form(""),
    listing_id: int = Form(0),
    next_url: str = Form("/"),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Save a listing to favourites, or remove it when it is already saved."""
    target = safe_next_url(next_url)
    if current_user is None:
        return RedirectResponse(
            f"/login?next={quote(target, safe='/')}", status_code=303
        )
    if current_user.role != "tourist":
        raise HTTPException(
            status_code=403, detail="Only tourist accounts can save favourites."
        )
    if listing_type not in LISTING_TYPES:
        raise HTTPException(status_code=404, detail="Listing not found.")

    try:
        toggle_favourite(db, current_user.id, listing_type, listing_id)
    except FavouriteNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")

    return RedirectResponse(target, status_code=303)


@router.get("/my/favourites")
def my_favourites_page(
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Favourites saved by the logged-in tourist."""
    guard = tourist_guard(request, current_user)
    if guard:
        return guard

    favourites = list_favourite_cards(db, current_user.id)
    return templates.TemplateResponse(
        request=request,
        name="tourist/favourites.html",
        context={
            "page_title": "Favourites",
            "current_user": current_user,
            "favourites": favourites,
        },
    )
