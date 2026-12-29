from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ServiceImage, ServiceProvider
from app.services.listings import ListingNotFound, get_own_listing
from app.utils.uploads import UploadError, delete_upload, save_service_image

IMAGE_COLUMNS = {
    "accommodation": "accommodation_id",
    "transport": "transport_service_id",
    "tourism": "tourism_service_id",
}
MAX_IMAGES_PER_LISTING = 6


class ImageError(Exception):
    """The image cannot be added, for example a wrong file type."""


def _column(listing_type: str) -> str:
    column = IMAGE_COLUMNS.get(listing_type)
    if column is None:
        raise ImageError("Unknown listing type.")
    return column


def list_images(db: Session, listing_type: str, listing_id: int) -> list[ServiceImage]:
    column = getattr(ServiceImage, _column(listing_type))
    return list(
        db.scalars(
            select(ServiceImage)
            .where(column == listing_id)
            .order_by(ServiceImage.sort_order, ServiceImage.id)
        )
    )


def add_image(
    db: Session,
    listing_type: str,
    listing_id: int,
    user_id: int,
    file: UploadFile,
) -> ServiceImage:
    column_name = _column(listing_type)
    existing = list_images(db, listing_type, listing_id)
    if len(existing) >= MAX_IMAGES_PER_LISTING:
        raise ImageError(
            f"A listing can have at most {MAX_IMAGES_PER_LISTING} images."
        )

    try:
        relative_path = save_service_image(file)
    except UploadError as error:
        raise ImageError(str(error))

    image = ServiceImage(
        file_path=relative_path,
        uploaded_by_id=user_id,
        is_primary=len(existing) == 0,
        sort_order=len(existing),
        **{column_name: listing_id},
    )
    db.add(image)
    try:
        db.commit()
    except Exception:
        # Do not leave an unused file on disk when the database save fails.
        db.rollback()
        delete_upload(relative_path)
        raise
    db.refresh(image)
    return image


def get_own_image(db: Session, provider: ServiceProvider, image_id: int) -> ServiceImage:
    """Return the image only when its listing belongs to this provider."""
    image = db.get(ServiceImage, image_id)
    if image is None:
        raise ImageError("Image not found.")

    if image.accommodation_id is not None:
        listing_type, listing_id = "accommodation", image.accommodation_id
    elif image.transport_service_id is not None:
        listing_type, listing_id = "transport", image.transport_service_id
    else:
        listing_type, listing_id = "tourism", image.tourism_service_id

    try:
        get_own_listing(db, provider.id, listing_type, listing_id)
    except ListingNotFound:
        raise ImageError("Image not found.")
    return image


def delete_image(db: Session, provider: ServiceProvider, image_id: int) -> None:
    image = get_own_image(db, provider, image_id)
    path = image.file_path
    db.delete(image)
    db.commit()
    delete_upload(path)
