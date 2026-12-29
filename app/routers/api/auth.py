from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_user, start_user_session
from app.models import User
from app.schemas.auth import LoginRequest, RegisterRequest, UserResponse
from app.services.auth import (
    EmailAlreadyRegistered,
    authenticate_user,
    register_user,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=201)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Create a tourist or provider account and log in right away."""
    try:
        user = register_user(
            db,
            full_name=payload.full_name,
            email=payload.email,
            password=payload.password,
            role=payload.role,
        )
    except EmailAlreadyRegistered:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists.",
        )

    start_user_session(request, user)
    return user


@router.post("/login", response_model=UserResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Check email and password, then start a session."""
    user = authenticate_user(db, payload.email, payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    start_user_session(request, user)
    return user


@router.post("/logout")
def logout(request: Request):
    """Remove the session. Safe to call even when already logged out."""
    request.session.clear()
    return {"message": "Logged out."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the profile of the logged-in user."""
    return current_user
