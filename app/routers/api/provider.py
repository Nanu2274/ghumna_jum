from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import require_role
from app.models import User
from app.schemas.provider import (
    ProviderProfileCreate,
    ProviderProfileResponse,
    ProviderProfileUpdate,
)
from app.services.providers import (
    ProviderProfileError,
    create_provider_profile,
    get_provider_by_user,
    serialize_provider,
    update_provider_profile,
)

router = APIRouter(prefix="/provider", tags=["Provider profile"])


@router.get("/profile", response_model=ProviderProfileResponse)
def get_profile(
    current_user: User = Depends(require_role("provider")),
    db: Session = Depends(get_db),
):
    """Return the business profile of the logged-in provider."""
    provider = get_provider_by_user(db, current_user.id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Create your business profile first.")
    return serialize_provider(provider)


@router.post("/profile", response_model=ProviderProfileResponse, status_code=201)
def create_profile(
    payload: ProviderProfileCreate,
    current_user: User = Depends(require_role("provider")),
    db: Session = Depends(get_db),
):
    """Create the business profile. It starts as 'pending' until an admin approves it."""
    if get_provider_by_user(db, current_user.id) is not None:
        raise HTTPException(status_code=409, detail="You already have a business profile.")
    try:
        provider = create_provider_profile(db, current_user, payload)
    except ProviderProfileError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return serialize_provider(provider)


@router.put("/profile", response_model=ProviderProfileResponse)
def update_profile(
    payload: ProviderProfileUpdate,
    current_user: User = Depends(require_role("provider")),
    db: Session = Depends(get_db),
):
    """Update the business profile of the logged-in provider."""
    provider = get_provider_by_user(db, current_user.id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Create your business profile first.")
    try:
        provider = update_provider_profile(db, provider, payload)
    except ProviderProfileError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return serialize_provider(provider)
