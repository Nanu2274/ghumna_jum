from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_optional_user, tourist_guard
from app.models import User
from app.routers.pages.provider import provider_guard
from app.schemas.enquiry import EnquiryCreate, EnquiryReply
from app.services.enquiries import (
    EnquiryNotFound,
    count_provider_enquiries_by_status,
    create_enquiry,
    list_provider_enquiries,
    list_tourist_enquiries,
    reply_to_enquiry,
)
from app.services.providers import get_provider_by_user
from app.templating import templates
from app.utils.forms import blank_to_none, first_error_message, safe_next_url, with_query

router = APIRouter(tags=["Enquiries"])

ENQUIRY_STATUSES = ["pending", "responded", "accepted", "rejected", "closed"]


# --------------------------------- Tourist ----------------------------------


@router.post("/enquiries")
def enquiry_create(
    request: Request,
    listing_type: str = Form(""),
    listing_id: str = Form(""),
    message: str = Form(""),
    preferred_date: str = Form(""),
    number_of_people: str = Form(""),
    next_url: str = Form("/"),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Send an enquiry to the provider of one listing, then go back to that page."""
    target = safe_next_url(next_url)
    if current_user is None:
        return RedirectResponse(
            f"/login?next={quote(target, safe='/')}", status_code=303
        )
    if current_user.role != "tourist":
        raise HTTPException(
            status_code=403, detail="Only tourist accounts can send enquiries."
        )

    try:
        payload = EnquiryCreate(
            listing_type=listing_type,
            listing_id=listing_id,
            message=message,
            preferred_date=blank_to_none(preferred_date),
            number_of_people=blank_to_none(number_of_people),
        )
    except ValidationError as exc:
        return RedirectResponse(
            with_query(
                target,
                f"enquiry_error={quote(first_error_message(exc))}#enquiry",
            ),
            status_code=303,
        )

    try:
        create_enquiry(
            db,
            current_user,
            payload.listing_type,
            payload.listing_id,
            payload.message,
            payload.preferred_date,
            payload.number_of_people,
        )
    except EnquiryNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")

    return RedirectResponse(with_query(target, "enquiry=sent#enquiry"), status_code=303)


@router.get("/my/enquiries")
def my_enquiries_page(
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """History of enquiries sent by the logged-in tourist."""
    guard = tourist_guard(request, current_user)
    if guard:
        return guard

    enquiries = list_tourist_enquiries(db, current_user.id)
    return templates.TemplateResponse(
        request=request,
        name="tourist/enquiries.html",
        context={
            "page_title": "My enquiries",
            "current_user": current_user,
            "enquiries": enquiries,
        },
    )


# --------------------------------- Provider ----------------------------------


@router.get("/provider/enquiries")
def provider_enquiries_page(
    request: Request,
    status: str | None = Query(None),
    replied: str | None = Query(None),
    reply_error: str | None = Query(None),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Enquiry inbox of the logged-in provider."""
    guard = provider_guard(request, current_user)
    if guard:
        return guard

    provider = get_provider_by_user(db, current_user.id)
    if provider is None:
        return RedirectResponse("/provider/profile", status_code=303)

    status_filter = status if status in ENQUIRY_STATUSES else None
    enquiries = list_provider_enquiries(db, provider.id, status_filter)
    return templates.TemplateResponse(
        request=request,
        name="provider/enquiries.html",
        context={
            "page_title": "Enquiries",
            "current_user": current_user,
            "provider": provider,
            "active_tab": "enquiries",
            "enquiries": enquiries,
            "status_filter": status_filter,
            "counts": count_provider_enquiries_by_status(db, provider.id),
            "reply_statuses": ["responded", "accepted", "rejected", "closed"],
            "replied": replied == "1",
            "reply_error": (reply_error or "")[:300] or None,
        },
    )


@router.post("/provider/enquiries/{enquiry_id}/reply")
def provider_reply(
    enquiry_id: int,
    request: Request,
    response: str = Form(""),
    status: str = Form("responded"),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Save the provider's reply to one of their own enquiries."""
    guard = provider_guard(request, current_user)
    if guard:
        return guard

    provider = get_provider_by_user(db, current_user.id)
    if provider is None:
        return RedirectResponse("/provider/profile", status_code=303)

    try:
        payload = EnquiryReply(response=response, status=status)
    except ValidationError as exc:
        return RedirectResponse(
            with_query(
                "/provider/enquiries",
                f"reply_error={quote(first_error_message(exc))}",
            ),
            status_code=303,
        )

    try:
        reply_to_enquiry(db, provider.id, enquiry_id, payload.response, payload.status)
    except EnquiryNotFound:
        raise HTTPException(status_code=404, detail="Enquiry not found.")

    return RedirectResponse("/provider/enquiries?replied=1", status_code=303)
