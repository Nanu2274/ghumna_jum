from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, UserProfile
from app.utils.security import hash_password, verify_password


class EmailAlreadyRegistered(Exception):
    """Raised when a new account uses an email that already exists."""


def register_user(
    db: Session,
    full_name: str,
    email: str,
    password: str,
    role: str = "tourist",
) -> User:
    """Create a new user account with an empty profile."""
    normalized_email = email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise EmailAlreadyRegistered()

    user = User(
        full_name=full_name,
        email=normalized_email,
        password_hash=hash_password(password),
        role=role,
    )
    user.profile = UserProfile()
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    """Return the user when the email and password match an active account."""
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    # Always check the password hash when a user exists, so both wrong email
    # and wrong password take similar time.
    if user is None or not verify_password(password, user.password_hash):
        return None
    if not user.is_active:
        return None
    return user
