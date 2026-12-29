from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_optional_user
from app.models import User
from app.schemas.admin import ListingDecision, ProviderDecision, ReviewModeration
from app.services import admin as admin_service
from app.services.admin import AdminActionError, AdminNotFound
from app.services.dashboard import admin_stats
from app.templating import templates
from app.utils.forms import first_error_message, safe_next_url, with_query

router = APIRouter(prefix="/admin", tags=["Admin pages"])

PROVIDER_STATUSES = ("pending", "approved", "rejected")
LISTING_STATUSES = ("pending", "approved", "rejected", "draft")
REVIEW_STATUSES = ("published", "hidden")
USER_ROLES = ("tourist", "provider", "admin")


def admin_guard(request: Request, user: User | None):
    """Guests go to login. Logged-in non-admin users get 403."""
    if user is None:
        next_path = quote(request.url.path, safe="/")
        return RedirectResponse(f"/login?next={next_path}", status_code=303)
    if user.role != "admin":
        raise HTTPException(
            status_code=403, detail="This page is for administrators only."
        )
    return None


def done_redirect(target: str, key: str = "done", message: str = "1"):
    """Go back to the same admin page with a short status message in the URL."""
    return RedirectResponse(
        with_query(safe_next_url(target), f"{key}={quote(message)}"), status_code=303
    )


# --------------------------------- Dashboard ---------------------------------


@router.get("/")
def admin_home(
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = admin_guard(request, current_user)
    if guard:
        return guard

    return templates.TemplateResponse(
        request=request,
        name="admin/home.html",
        context={
            "page_title": "Admin dashboard",
            "current_user": current_user,
            "active_tab": "home",
            "stats": admin_stats(db),
        },
    )


# ----------------------------- Provider approvals ----------------------------


@router.get("/providers")
def admin_providers_page(
    request: Request,
    status: str | None = Query(None),
    done: str | None = Query(None),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = admin_guard(request, current_user)
    if guard:
        return guard

    status_filter = status if status in PROVIDER_STATUSES else None
    return templates.TemplateResponse(
        request=request,
        name="admin/providers.html",
        context={
            "page_title": "Provider approvals",
            "current_user": current_user,
            "active_tab": "providers",
            "providers": admin_service.list_providers_for_admin(db, status_filter),
            "status_filter": status_filter,
            "counts": admin_service.count_providers_by_status(db),
            "done": done == "1",
        },
    )


@router.post("/providers/{provider_id}/decision")
def admin_provider_decision(
    provider_id: int,
    request: Request,
    action: str = Form(""),
    remarks: str = Form(""),
    next_url: str = Form("/admin/providers"),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = admin_guard(request, current_user)
    if guard:
        return guard

    try:
        payload = ProviderDecision(action=action, remarks=remarks)
    except ValidationError as exc:
        return done_redirect(next_url, "error", first_error_message(exc))

    try:
        admin_service.decide_provider(
            db, current_user, provider_id, payload.action, payload.remarks
        )
    except AdminNotFound:
        raise HTTPException(status_code=404, detail="Provider not found.")
    except AdminActionError as exc:
        return done_redirect(next_url, "error", str(exc))
    return done_redirect(next_url)


# ------------------------------ Listing approvals ----------------------------


@router.get("/listings")
def admin_listings_page(
    request: Request,
    status: str = Query("pending"),
    type: str = Query("all"),
    done: str | None = Query(None),
    error: str | None = Query(None),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = admin_guard(request, current_user)
    if guard:
        return guard

    status_filter = status if status in LISTING_STATUSES else None
    type_filter = type if type in admin_service.LISTING_MODELS else "all"
    listings = admin_service.list_listings_for_admin(
        db, listing_type=type_filter, status=status_filter
    )
    return templates.TemplateResponse(
        request=request,
        name="admin/listings.html",
        context={
            "page_title": "Listing approvals",
            "current_user": current_user,
            "active_tab": "listings",
            "listings": listings,
            "status_filter": status_filter,
            "type_filter": type_filter,
            "counts": admin_service.listing_status_counts(db),
            "done": done == "1",
            "error": (error or "")[:300] or None,
            "next_url": str(request.url.path) + (f"?{request.url.query}" if request.url.query else ""),
        },
    )


@router.post("/listings/{listing_type}/{listing_id}/decision")
def admin_listing_decision(
    listing_type: str,
    listing_id: int,
    request: Request,
    action: str = Form(""),
    note: str = Form(""),
    next_url: str = Form("/admin/listings"),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = admin_guard(request, current_user)
    if guard:
        return guard

    try:
        payload = ListingDecision(action=action, note=note)
    except ValidationError as exc:
        return done_redirect(next_url, "error", first_error_message(exc))

    try:
        admin_service.decide_listing(
            db, current_user, listing_type, listing_id, payload.action, payload.note
        )
    except AdminNotFound:
        raise HTTPException(status_code=404, detail="Listing not found.")
    except AdminActionError as exc:
        return done_redirect(next_url, "error", str(exc))
    return done_redirect(next_url)


# ------------------------------ Review moderation ----------------------------


@router.get("/reviews")
def admin_reviews_page(
    request: Request,
    status: str | None = Query(None),
    done: str | None = Query(None),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = admin_guard(request, current_user)
    if guard:
        return guard

    status_filter = status if status in REVIEW_STATUSES else None
    return templates.TemplateResponse(
        request=request,
        name="admin/reviews.html",
        context={
            "page_title": "Review moderation",
            "current_user": current_user,
            "active_tab": "reviews",
            "reviews": admin_service.list_reviews_for_admin(db, status_filter),
            "status_filter": status_filter,
            "counts": admin_service.review_status_counts(db),
            "done": done == "1",
            "next_url": str(request.url.path) + (f"?{request.url.query}" if request.url.query else ""),
        },
    )


@router.post("/reviews/{review_id}/moderation")
def admin_review_moderation(
    review_id: int,
    request: Request,
    action: str = Form(""),
    next_url: str = Form("/admin/reviews"),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = admin_guard(request, current_user)
    if guard:
        return guard

    try:
        payload = ReviewModeration(action=action)
    except ValidationError:
        return done_redirect(next_url, "error", "Choose hide or publish.")

    try:
        admin_service.moderate_review(db, review_id, payload.action)
    except AdminNotFound:
        raise HTTPException(status_code=404, detail="Review not found.")
    except AdminActionError as exc:
        return done_redirect(next_url, "error", str(exc))
    return done_redirect(next_url)


# ------------------------------- User management -----------------------------


@router.get("/users")
def admin_users_page(
    request: Request,
    role: str | None = Query(None),
    q: str = Query("", max_length=100),
    error: str | None = Query(None),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = admin_guard(request, current_user)
    if guard:
        return guard

    role_filter = role if role in USER_ROLES else None
    return templates.TemplateResponse(
        request=request,
        name="admin/users.html",
        context={
            "page_title": "Users",
            "current_user": current_user,
            "active_tab": "users",
            "users": admin_service.list_users_for_admin(db, role_filter, q),
            "role_filter": role_filter,
            "query": q,
            "error": (error or "")[:300] or None,
            "next_url": str(request.url.path) + (f"?{request.url.query}" if request.url.query else ""),
        },
    )


@router.post("/users/{user_id}/toggle-active")
def admin_user_toggle(
    user_id: int,
    request: Request,
    next_url: str = Form("/admin/users"),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    guard = admin_guard(request, current_user)
    if guard:
        return guard

    try:
        admin_service.toggle_user_active(db, current_user, user_id)
    except AdminNotFound:
        raise HTTPException(status_code=404, detail="User not found.")
    except AdminActionError as exc:
        return done_redirect(next_url, "error", str(exc))
    return done_redirect(next_url)
