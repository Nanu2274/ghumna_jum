from urllib.parse import quote

from fastapi import Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User

# Key used inside the signed session cookie.
SESSION_USER_KEY = "user_id"


def start_user_session(request: Request, user: User) -> None:
    """Store the logged-in user in the signed session cookie."""
    request.session.clear()
    request.session[SESSION_USER_KEY] = user.id
    request.session["role"] = user.role


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    """Return the logged-in user, or None for a visitor. Used by HTML pages."""
    user_id = request.session.get(SESSION_USER_KEY)
    if user_id is None:
        return None

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        # The account was removed or deactivated after login.
        request.session.clear()
        return None
    return user


def get_current_user(
    request: Request, db: Session = Depends(get_db)
) -> User:
    """Return the logged-in user. API calls without login get HTTP 401."""
    user = get_optional_user(request, db)
    if user is None:
        raise HTTPException(status_code=401, detail="Login is required.")
    return user


def tourist_guard(request: Request, user: User | None, next_path: str | None = None):
    """HTML page guard for tourist features.

    Guests are sent to the login page. Logged-in users with another role get 403.
    """
    if user is None:
        target = next_path or request.url.path
        return RedirectResponse(
            f"/login?next={quote(target, safe='/')}", status_code=303
        )
    if user.role != "tourist":
        raise HTTPException(
            status_code=403, detail="This feature is for tourist accounts only."
        )
    return None


def require_role(*allowed_roles: str):
    """Build a dependency that allows only the listed user roles.

    A visitor gets 401 (not logged in). A logged-in user with another role
    gets 403 (not allowed).
    """

    def role_dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to do this.",
            )
        return current_user

    return role_dependency
