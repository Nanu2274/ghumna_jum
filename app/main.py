from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import BASE_DIR, settings
from app.routers.api import auth as api_auth
from app.routers.api import health
from app.routers.api import provider as api_provider
from app.routers.api import public as api_public
from app.routers.pages import admin as page_admin
from app.routers.pages import auth as page_auth
from app.routers.pages import home
from app.routers.pages import enquiries as page_enquiries
from app.routers.pages import favourites as page_favourites
from app.routers.pages import provider as page_provider
from app.routers.pages import public as page_public
from app.routers.pages import reviews as page_reviews

STATIC_DIR = BASE_DIR / "app" / "static"

# How long a login lasts, in seconds (7 days).
SESSION_MAX_AGE = 60 * 60 * 24 * 7


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description="Local tourism services discovery and travel assistance platform for Nepal.",
        version="0.1.0",
    )

    # Signed cookie session. The browser cannot read or change its contents
    # without the secret key. "https_only" is on in production only.
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.secret_key,
        session_cookie=settings.session_cookie_name,
        max_age=SESSION_MAX_AGE,
        same_site="lax",
        https_only=settings.environment == "production",
    )

    # Serve CSS, JavaScript and images from app/static.
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    # Uploaded listing photos are saved on disk. The folder must exist first.
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/uploads",
        StaticFiles(directory=settings.upload_dir),
        name="uploads",
    )

    app.include_router(health.router, prefix="/api/v1", tags=["Health"])
    app.include_router(api_auth.router, prefix="/api/v1")
    app.include_router(api_provider.router, prefix="/api/v1")
    app.include_router(api_public.router, prefix="/api/v1")
    app.include_router(home.router)
    app.include_router(page_auth.router)
    app.include_router(page_provider.router)
    app.include_router(page_public.router)
    app.include_router(page_enquiries.router)
    app.include_router(page_favourites.router)
    app.include_router(page_reviews.router)
    app.include_router(page_admin.router)

    return app


app = create_app()
