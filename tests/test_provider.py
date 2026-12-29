"""Tests for provider profile and listing management."""

import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.main import app
from app.models import (
    Accommodation,
    District,
    Municipality,
    Province,
    ServiceCategory,
    ServiceProvider,
    ServiceImage,
    TourismService,
    TransportRoute,
    TransportService,
    User,
)
from app.utils.uploads import delete_upload

PASSWORD = "Testpass1"
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 64


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def tracker():
    """Remember test users and uploaded files, and remove them afterwards."""
    state = {"emails": [], "files": []}
    yield state

    db = SessionLocal()
    try:
        for email in state["emails"]:
            user = db.scalar(select(User).where(User.email == email))
            if user is not None:
                db.delete(user)
                db.commit()
    finally:
        db.close()
    for path in state["files"]:
        delete_upload(path)


def new_email(tracker) -> str:
    email = f"provider.{uuid.uuid4().hex[:10]}@ghumna.test"
    tracker["emails"].append(email)
    return email


def reference_ids() -> dict:
    """Ids of seeded reference rows used to build valid forms."""
    db = SessionLocal()
    try:
        category = db.scalar(
            select(ServiceCategory).where(ServiceCategory.slug == "accommodation")
        )
        child = db.scalar(
            select(ServiceCategory).where(ServiceCategory.slug == "three-star-hotel")
        )
        province = db.scalar(select(Province).where(Province.name == "Koshi"))
        other_province = db.scalar(select(Province).where(Province.name == "Bagmati"))
        district = db.scalar(select(District).where(District.name == "Sunsari"))
        municipality = db.scalar(
            select(Municipality).where(Municipality.name == "Dharan")
        )
        return {
            "category_id": category.id,
            "child_category_id": child.id,
            "province_id": province.id,
            "other_province_id": other_province.id,
            "district_id": district.id,
            "municipality_id": municipality.id,
        }
    finally:
        db.close()


def set_provider_status(provider_id: int, status: str) -> None:
    """Simulate an admin decision until the admin module exists."""
    db = SessionLocal()
    try:
        provider = db.get(ServiceProvider, provider_id)
        provider.approval_status = status
        provider.approved_at = datetime.now(timezone.utc) if status == "approved" else None
        db.commit()
    finally:
        db.close()


def register_provider(client, tracker, approve: bool = True) -> dict:
    """Register a provider through the API and create a business profile."""
    ids = reference_ids()
    email = new_email(tracker)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Provider",
            "email": email,
            "password": PASSWORD,
            "role": "provider",
        },
    )
    assert response.status_code == 201
    profile = client.post(
        "/api/v1/provider/profile",
        json={
            "business_name": "Test Stay (Demo)",
            "category_id": ids["category_id"],
            "description": "Test profile.",
            "contact_email": email,
            "contact_phone": "+977-00-0000001",
            "address": "Test address",
            "province_id": ids["province_id"],
            "district_id": ids["district_id"],
            "municipality_id": ids["municipality_id"],
        },
    )
    assert profile.status_code == 201
    provider_id = profile.json()["id"]
    if approve:
        set_provider_status(provider_id, "approved")
    return {"email": email, "provider_id": provider_id, **ids}


def logout(client) -> None:
    client.post("/api/v1/auth/logout")


def test_provider_profile_api(client, tracker):
    ids = reference_ids()
    email = new_email(tracker)
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Profile Provider",
            "email": email,
            "password": PASSWORD,
            "role": "provider",
        },
    )

    # No profile yet.
    assert client.get("/api/v1/provider/profile").status_code == 404

    payload = {
        "business_name": "Koshi Test Stay (Demo)",
        "category_id": ids["category_id"],
        "description": "Demo profile",
        "contact_email": email,
        "contact_phone": "+977-00-0000002",
        "address": "Dharan",
        "province_id": ids["province_id"],
        "district_id": ids["district_id"],
        "municipality_id": ids["municipality_id"],
    }
    created = client.post("/api/v1/provider/profile", json=payload)
    assert created.status_code == 201
    body = created.json()
    assert body["approval_status"] == "pending"
    assert body["category_name"] == "Accommodation"
    assert body["district_name"] == "Sunsari"
    assert body["municipality_name"] == "Dharan"

    # A second profile for the same user is not allowed.
    assert client.post("/api/v1/provider/profile", json=payload).status_code == 409

    # Update the business name.
    payload["business_name"] = "Koshi Test Stay Updated (Demo)"
    updated = client.put("/api/v1/provider/profile", json=payload)
    assert updated.status_code == 200
    assert updated.json()["business_name"] == "Koshi Test Stay Updated (Demo)"

    # A child category is not a valid main business category.
    bad_category = dict(payload, category_id=ids["child_category_id"])
    assert client.put("/api/v1/provider/profile", json=bad_category).status_code == 400

    # The district must be inside the selected province.
    bad_place = dict(payload, province_id=ids["other_province_id"])
    assert client.put("/api/v1/provider/profile", json=bad_place).status_code == 400


def test_provider_profile_api_role_checks(client, tracker):
    email = new_email(tracker)
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Role Check",
            "email": email,
            "password": PASSWORD,
            "role": "provider",
        },
    )
    ids = reference_ids()
    client.post(
        "/api/v1/provider/profile",
        json={
            "business_name": "Role Check (Demo)",
            "category_id": ids["category_id"],
            "contact_email": email,
            "contact_phone": "+977-00-0000003",
            "province_id": ids["province_id"],
            "district_id": ids["district_id"],
        },
    )

    # Guest: 401 on the API, redirect on the page.
    logout(client)
    assert client.get("/api/v1/provider/profile").status_code == 401
    page = client.get("/provider/", follow_redirects=False)
    assert page.status_code == 303
    assert page.headers["location"].startswith("/login?next=")

    # Tourist: 403 on API and page.
    logged_in = client.post(
        "/api/v1/auth/login",
        json={"email": "tourist@ghumna.test", "password": "Demo@1234"},
    )
    assert logged_in.status_code == 200
    assert client.get("/api/v1/provider/profile").status_code == 403
    assert client.get("/provider/").status_code == 403


def test_pending_provider_cannot_add_listing(client, tracker):
    register_provider(client, tracker, approve=False)

    page = client.get("/provider/accommodations/new", follow_redirects=False)
    assert page.status_code == 303
    assert page.headers["location"] == "/provider/"

    home = client.get("/provider/")
    assert home.status_code == 200
    assert "waiting for administrator approval" in home.text


def test_accommodation_create_edit_upload_and_delete(client, tracker):
    info = register_provider(client, tracker)
    ids = info

    # Listing form page loads for an approved provider.
    new_page = client.get("/provider/accommodations/new")
    assert new_page.status_code == 200
    assert "Add accommodation" in new_page.text

    create = client.post(
        "/provider/accommodations/new",
        data={
            "name": "Test Hill Hotel (Demo)",
            "category_id": str(ids["child_category_id"]),
            "description": "Demo hotel for tests",
            "address": "Dharan",
            "district_id": str(ids["district_id"]),
            "municipality_id": str(ids["municipality_id"]),
            "price_min": "2500",
            "price_max": "5000",
            "facilities": "Wi-Fi, Hot water, wi-fi",
            "room_row_type": ["Standard Room", "Deluxe Room"],
            "room_row_capacity": ["2", "3"],
            "room_row_price": ["2500", "4500"],
        },
        follow_redirects=False,
    )
    assert create.status_code == 303

    db = SessionLocal()
    try:
        accommodation = db.scalar(
            select(Accommodation).where(Accommodation.provider_id == info["provider_id"])
        )
        assert accommodation is not None
        listing_id = accommodation.id
        assert accommodation.status == "pending"
        assert len(accommodation.rooms) == 2
        # Duplicate facility names are removed (the list is sorted by name).
        assert sorted(f.name for f in accommodation.facilities) == ["Hot water", "Wi-Fi"]
    finally:
        db.close()

    assert create.headers["location"] == f"/provider/accommodations/{listing_id}/edit"

    # Upload a valid PNG image.
    upload = client.post(
        f"/provider/accommodation/{listing_id}/images",
        files={"file": ("photo.png", PNG_BYTES, "image/png")},
        follow_redirects=False,
    )
    assert upload.status_code == 303
    assert "image_error" not in upload.headers["location"]

    db = SessionLocal()
    try:
        image = db.scalar(
            select(ServiceImage).where(ServiceImage.accommodation_id == listing_id)
        )
        assert image is not None
        image_id = image.id
        tracker["files"].append(image.file_path)
        assert image.file_path.startswith("services/")
    finally:
        db.close()

    image_url = f"/uploads/{tracker['files'][-1]}"
    assert client.get(image_url).status_code == 200

    # A text file is rejected and stored as nothing.
    bad_upload = client.post(
        f"/provider/accommodation/{listing_id}/images",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
        follow_redirects=False,
    )
    assert bad_upload.status_code == 303
    assert "image_error=" in bad_upload.headers["location"]

    # A file with .png name but wrong bytes is rejected too.
    fake_png = client.post(
        f"/provider/accommodation/{listing_id}/images",
        files={"file": ("fake.png", b"not really an image", "image/png")},
        follow_redirects=False,
    )
    assert fake_png.status_code == 303
    assert "image_error=" in fake_png.headers["location"]

    db = SessionLocal()
    try:
        count = len(
            list(
                db.scalars(
                    select(ServiceImage).where(
                        ServiceImage.accommodation_id == listing_id
                    )
                )
            )
        )
        assert count == 1
    finally:
        db.close()

    # Edit the listing: one room only, new name, price range.
    edit = client.post(
        f"/provider/accommodations/{listing_id}/edit",
        data={
            "name": "Test Hill Hotel Renamed (Demo)",
            "category_id": str(ids["child_category_id"]),
            "district_id": str(ids["district_id"]),
            "price_min": "3000",
            "price_max": "6000",
            "facilities": "Wi-Fi",
            "room_row_type": ["Deluxe Room"],
            "room_row_capacity": ["3"],
            "room_row_price": ["6000"],
        },
        follow_redirects=False,
    )
    assert edit.status_code == 303

    db = SessionLocal()
    try:
        db.expire_all()
        accommodation = db.get(Accommodation, listing_id)
        assert accommodation.name == "Test Hill Hotel Renamed (Demo)"
        assert accommodation.status == "pending"
        assert [r.room_type for r in accommodation.rooms] == ["Deluxe Room"]
    finally:
        db.close()

    # Validation error: maximum price is lower than minimum price.
    bad_edit = client.post(
        f"/provider/accommodations/{listing_id}/edit",
        data={
            "name": "Test Hill Hotel (Demo)",
            "category_id": str(ids["child_category_id"]),
            "district_id": str(ids["district_id"]),
            "price_min": "9000",
            "price_max": "1000",
        },
    )
    assert bad_edit.status_code == 400
    assert "Maximum price" in bad_edit.text

    # Delete the listing: row and image file are removed.
    db = SessionLocal()
    try:
        image_path = db.get(ServiceImage, image_id).file_path
    finally:
        db.close()

    delete = client.post(
        f"/provider/accommodations/{listing_id}/delete", follow_redirects=False
    )
    assert delete.status_code == 303
    db = SessionLocal()
    try:
        assert db.get(Accommodation, listing_id) is None
        assert db.get(ServiceImage, image_id) is None
    finally:
        db.close()

    from app.config import settings

    assert not (settings.upload_dir / image_path).exists()


def test_transport_and_tourism_listing_forms(client, tracker):
    info = register_provider(client, tracker)
    db = SessionLocal()
    try:
        transport_category = db.scalar(
            select(ServiceCategory).where(ServiceCategory.slug == "tourist-bus")
        )
        tourism_category = db.scalar(
            select(ServiceCategory).where(ServiceCategory.slug == "tour-guide")
        )
    finally:
        db.close()

    transport = client.post(
        "/provider/transport/new",
        data={
            "title": "Test Tourist Bus (Demo)",
            "category_id": str(transport_category.id),
            "vehicle_type": "Coach (demo)",
            "capacity": "30",
            "price_min": "500",
            "price_max": "800",
            "price_note": "per seat",
            "service_area": "Sunsari and Morang",
            "route_origin_name": ["Dharan"],
            "route_origin_district_id": [str(info["district_id"])],
            "route_destination_name": ["Biratnagar"],
            "route_destination_district_id": [str(info["district_id"])],
            "route_departure_time": ["07:00"],
            "route_estimated_fare": ["600"],
            "route_duration_hours": ["1.5"],
        },
        follow_redirects=False,
    )
    assert transport.status_code == 303

    db = SessionLocal()
    try:
        service = db.scalar(
            select(TransportService).where(
                TransportService.provider_id == info["provider_id"]
            )
        )
        assert service is not None
        assert service.status == "pending"
        assert service.capacity == 30
        transport_id = service.id
        route = db.scalar(
            select(TransportRoute).where(
                TransportRoute.transport_service_id == transport_id
            )
        )
        assert route is not None
        assert route.origin_name == "Dharan"
        assert route.departure_time.strftime("%H:%M") == "07:00"
        assert route.origin_district_id == info["district_id"]
    finally:
        db.close()

    tourism = client.post(
        "/provider/tourism/new",
        data={
            "name": "Test City Guide (Demo)",
            "category_id": str(tourism_category.id),
            "description": "Demo guide service",
            "price": "2500",
            "price_unit": "per day",
            "service_area": "Dharan",
        },
        follow_redirects=False,
    )
    assert tourism.status_code == 303

    db = SessionLocal()
    try:
        tourism_service = db.scalar(
            select(TourismService).where(
                TourismService.provider_id == info["provider_id"]
            )
        )
        assert tourism_service is not None
        assert tourism_service.status == "pending"
        assert tourism_service.price_unit == "per day"
    finally:
        db.close()

    # Bad route: origin is empty.
    bad_transport = client.post(
        "/provider/transport/new",
        data={
            "title": "Bad Route Bus (Demo)",
            "category_id": str(transport_category.id),
            "route_origin_name": [""],
            "route_destination_name": ["Biratnagar"],
        },
    )
    assert bad_transport.status_code == 400

    # Provider home lists the new listings with status.
    home = client.get("/provider/")
    assert home.status_code == 200
    assert "Test Tourist Bus (Demo)" in home.text
    assert "Test City Guide (Demo)" in home.text
    assert "pending" in home.text


def test_provider_cannot_edit_or_delete_another_providers_listing(client, tracker):
    first = register_provider(client, tracker)
    ids = first

    # The accommodation root category is not valid for a tourism service.
    create = client.post(
        "/provider/tourism/new",
        data={
            "name": "Owner A Guide (Demo)",
            "category_id": str(reference_ids()["category_id"]),
        },
    )
    assert create.status_code == 400

    db = SessionLocal()
    try:
        tourism_category = db.scalar(
            select(ServiceCategory).where(ServiceCategory.slug == "tour-guide")
        )
    finally:
        db.close()

    create = client.post(
        "/provider/tourism/new",
        data={
            "name": "Owner A Guide (Demo)",
            "category_id": str(tourism_category.id),
        },
        follow_redirects=False,
    )
    assert create.status_code == 303
    db = SessionLocal()
    try:
        listing = db.scalar(
            select(TourismService).where(
                TourismService.provider_id == first["provider_id"]
            )
        )
        listing_id = listing.id
    finally:
        db.close()

    logout(client)

    # A second provider logs in and tries to touch the first listing.
    second = register_provider(client, tracker)

    edit_page = client.get(f"/provider/tourism/{listing_id}/edit")
    assert edit_page.status_code == 404

    edit_post = client.post(
        f"/provider/tourism/{listing_id}/edit",
        data={"name": "Hacked (Demo)", "category_id": str(tourism_category.id)},
    )
    assert edit_post.status_code == 404

    delete_post = client.post(f"/provider/tourism/{listing_id}/delete")
    assert delete_post.status_code == 404

    db = SessionLocal()
    try:
        listing = db.get(TourismService, listing_id)
        assert listing is not None
        assert listing.name == "Owner A Guide (Demo)"
        assert listing.provider_id == first["provider_id"]
    finally:
        db.close()
