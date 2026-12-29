from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root is one level above the app package.
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ghumna_jum"
    environment: str = "development"
    debug: bool = True

    database_url: str
    secret_key: str

    session_cookie_name: str = "ghumna_session"

    # File upload settings, used in the provider module.
    upload_dir: Path = BASE_DIR / "uploads"
    max_upload_size_mb: int = 5
    allowed_image_types: tuple[str, ...] = (
        "image/jpeg",
        "image/png",
        "image/webp",
    )

    @field_validator("database_url")
    @classmethod
    def add_psycopg_driver(cls, value: str) -> str:
        """Accept plain postgres:// URLs from hosts such as Render."""
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://"):]
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value[len("postgresql://"):]
        return value

    @field_validator("upload_dir")
    @classmethod
    def resolve_upload_dir(cls, value: Path) -> Path:
        """Relative UPLOAD_DIR values are taken from the project root."""
        return value if value.is_absolute() else BASE_DIR / value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
