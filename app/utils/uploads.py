from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.config import settings

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


class UploadError(Exception):
    """Raised when an uploaded file is not a safe image."""


def detect_image_extension(data: bytes) -> str | None:
    """Look at the first bytes of the file to find the real image type."""
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def save_service_image(file: UploadFile) -> str:
    """Check and save an uploaded image. Return the path inside uploads/.

    Checks: file name extension, declared content type, real file signature
    and file size. The saved file gets a random name, so the user cannot
    control the path or overwrite other files.
    """
    original_name = file.filename or ""
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise UploadError("Only JPG, PNG or WEBP images are allowed.")
    if file.content_type not in settings.allowed_image_types:
        raise UploadError("Only JPG, PNG or WEBP images are allowed.")

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    # Read one byte more than the limit, so an oversized file is detected
    # without loading the whole file into memory.
    data = file.file.read(max_bytes + 1)
    if not data:
        raise UploadError("The image file is empty.")
    if len(data) > max_bytes:
        raise UploadError(f"Image is too large. Maximum size is {settings.max_upload_size_mb} MB.")

    detected = detect_image_extension(data)
    if detected is None:
        raise UploadError("This file is not a valid JPG, PNG or WEBP image.")

    target_dir = settings.upload_dir / "services"
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{detected}"
    (target_dir / filename).write_bytes(data)
    return f"services/{filename}"


def delete_upload(relative_path: str) -> None:
    """Delete a file inside uploads/. Paths outside uploads/ are ignored."""
    upload_root = settings.upload_dir.resolve()
    path = (upload_root / relative_path).resolve()
    if upload_root in path.parents and path.exists():
        path.unlink()
