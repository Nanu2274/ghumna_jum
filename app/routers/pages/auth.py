from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_optional_user, start_user_session
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services.auth import (
    EmailAlreadyRegistered,
    authenticate_user,
    register_user,
)
from app.templating import templates
from app.utils.forms import first_error_message, safe_next_url

router = APIRouter(tags=["Authentication pages"])


@router.get("/register")
def register_page(
    request: Request, current_user=Depends(get_optional_user)
):
    if current_user is not None:
        return RedirectResponse("/", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={
            "page_title": "Register",
            "current_user": None,
            "error": None,
            "form": {"full_name": "", "email": "", "role": "tourist"},
        },
    )


@router.post("/register")
def register_submit(
    request: Request,
    full_name: str = Form(""),
    email: str = Form(""),
    password: str = Form(""),
    role: str = Form("tourist"),
    db: Session = Depends(get_db),
    current_user=Depends(get_optional_user),
):
    if current_user is not None:
        return RedirectResponse("/", status_code=303)

    form = {"full_name": full_name, "email": email, "role": role}
    try:
        payload = RegisterRequest(
            full_name=full_name, email=email, password=password, role=role
        )
    except ValidationError as error:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "page_title": "Register",
                "current_user": None,
                "error": first_error_message(error),
                "form": form,
            },
            status_code=400,
        )

    try:
        user = register_user(
            db,
            full_name=payload.full_name,
            email=payload.email,
            password=payload.password,
            role=payload.role,
        )
    except EmailAlreadyRegistered:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "page_title": "Register",
                "current_user": None,
                "error": "An account with this email already exists.",
                "form": form,
            },
            status_code=400,
        )

    start_user_session(request, user)
    return RedirectResponse("/", status_code=303)


@router.get("/login")
def login_page(
    request: Request,
    next: str | None = None,
    current_user=Depends(get_optional_user),
):
    next_url = safe_next_url(next)
    if current_user is not None:
        return RedirectResponse(next_url, status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "page_title": "Login",
            "current_user": None,
            "error": None,
            "form": {"email": ""},
            "next_url": next_url,
        },
    )


@router.post("/login")
def login_submit(
    request: Request,
    email: str = Form(""),
    password: str = Form(""),
    next_url: str = Form("/"),
    db: Session = Depends(get_db),
    current_user=Depends(get_optional_user),
):
    target = safe_next_url(next_url)
    if current_user is not None:
        return RedirectResponse(target, status_code=303)

    try:
        payload = LoginRequest(email=email, password=password)
    except ValidationError:
        payload = None

    user = (
        authenticate_user(db, payload.email, payload.password)
        if payload is not None
        else None
    )

    if user is None:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "page_title": "Login",
                "current_user": None,
                "error": "Invalid email or password.",
                "form": {"email": email},
                "next_url": target,
            },
            status_code=401,
        )

    start_user_session(request, user)
    return RedirectResponse(target, status_code=303)


@router.post("/logout")
def logout_submit(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)
