"""Tests for tourist enquiries, favourites and reviews, and the provider inbox."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.database import SessionLocal
from app.main import app
from app.models import (
    Accommodation,
    Enquiry,
    Favourite,
    Review,
    TourismService,
    TransportService,
    User,
)

PASSWORD = "Testpass1"


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def tracker():
    """Remember test users and delete them (and their rows) afterwards."""
    state = {"emails": []}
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


def register_tourist(client, tracker) -> str:
    email = f"tourist.{uuid.uuid4().hex[:10]}@ghumna.test"
    tracker["emails"].append(email)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Tourist",
            "email": email,
            "password": PASSWORD,
            "role": "tourist",
        },
    )
    assert response.status_code == 201
    return email


def get_user(email: str) -> User:
    db = SessionLocal()
    try:
        return db.scalar(select(User).where(User.email == email))
    finally:
        db.close()


def get_accommodation(name: str) -> Accommodation:
    db = SessionLocal()
    try:
        item = db.scalar(select(Accommodation).where(Accommodation.name == name))
        db.expunge(item)
        return item
    finally:
        db.close()


def get_tourism(name: str) -> TourismService:
    db = SessionLocal()
    try:
        item = db.scalar(select(TourismService).where(TourismService.name == name))
        db.expunge(item)
        return item
    finally:
        db.close()


def get_transport(title: str) -> TransportService:
    db = SessionLocal()
    try:
        item = db.scalar(
            select(TransportService).where(TransportService.title == title)
        )
        db.expunge(item)
        return item
    finally:
        db.close()


def count_enquiries(email: str) -> int:
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == email))
        return db.scalar(
            select(func.count()).select_from(Enquiry).where(Enquiry.tourist_id == user.id)
        )
    finally:
        db.close()


def provider_client(email: str, password: str = "Demo@1234") -> TestClient:
    """A separate test client logged in as a provider."""
    client = TestClient(app)
    response = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200
    return client


# --------------------------------- Enquiries ---------------------------------


def test_tourist_enquiry_and_provider_reply(client, tracker):
    email = register_tourist(client, tracker)
    accommodation = get_accommodation("Koshi Riverside Hotel (Demo)")
    detail_url = f"/accommodations/{accommodation.id}"

    page = client.get(detail_url)
    assert page.status_code == 200
    assert "Send an enquiry" in page.text

    message = "Is a family room free next week for four people?"
    response = client.post(
        "/enquiries",
        data={
            "listing_type": "accommodation",
            "listing_id": str(accommodation.id),
            "message": message,
            "preferred_date": "2027-01-15",
            "number_of_people": "4",
            "next_url": detail_url,
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "enquiry=sent" in response.headers["location"]

    db = SessionLocal()
    try:
        tourist = db.scalar(select(User).where(User.email == email))
        enquiry = db.scalar(
            select(Enquiry).where(Enquiry.tourist_id == tourist.id)
        )
        assert enquiry is not None
        enquiry_id = enquiry.id
        assert enquiry.provider_id == accommodation.provider_id
        assert enquiry.accommodation_id == accommodation.id
        assert enquiry.status == "pending"
        assert enquiry.message == message
        assert enquiry.preferred_date.isoformat() == "2027-01-15"
        assert enquiry.number_of_people == 4
    finally:
        db.close()

    # The tourist sees the enquiry and that there is no reply yet.
    mine = client.get("/my/enquiries")
    assert mine.status_code == 200
    assert "Koshi Riverside Hotel (Demo)" in mine.text
    assert message in mine.text
    assert "pending" in mine.text
    assert "No reply from the provider yet." in mine.text

    # The provider sees it in the inbox and replies.
    with provider_client("provider.stay@ghumna.test") as provider:
        inbox = provider.get("/provider/enquiries")
        assert inbox.status_code == 200
        assert message in inbox.text
        assert "Test Tourist" in inbox.text

        pending_only = provider.get("/provider/enquiries", params={"status": "pending"})
        assert message in pending_only.text
        closed_only = provider.get("/provider/enquiries", params={"status": "closed"})
        assert message not in closed_only.text

        reply = provider.post(
            f"/provider/enquiries/{enquiry_id}/reply",
            data={"response": "Yes, the family room is free.", "status": "accepted"},
            follow_redirects=False,
        )
        assert reply.status_code == 303
        assert reply.headers["location"] == "/provider/enquiries?replied=1"

    db = SessionLocal()
    try:
        db.expire_all()
        enquiry = db.get(Enquiry, enquiry_id)
        assert enquiry.status == "accepted"
        assert enquiry.provider_response == "Yes, the family room is free."
        assert enquiry.responded_at is not None
    finally:
        db.close()

    # The tourist now sees the reply and the new status.
    mine = client.get("/my/enquiries")
    assert "Yes, the family room is free." in mine.text
    assert "accepted" in mine.text


def test_enquiry_validation_and_permissions(client, tracker):
    accommodation = get_accommodation("Koshi Riverside Hotel (Demo)")
    pending_accommodation = get_accommodation("Dhankuta Hill Guesthouse (Demo)")
    detail_url = f"/accommodations/{accommodation.id}"
    valid_message = "Please share your room rates for three nights."

    # Guest is sent to the login page.
    guest = client.post(
        "/enquiries",
        data={
            "listing_type": "accommodation",
            "listing_id": str(accommodation.id),
            "message": valid_message,
            "next_url": detail_url,
        },
        follow_redirects=False,
    )
    assert guest.status_code == 303
    assert guest.headers["location"].startswith("/login?next=")
    guest_page = client.get("/my/enquiries", follow_redirects=False)
    assert guest_page.status_code == 303

    email = register_tourist(client, tracker)
    count_before = count_enquiries(email)

    # Message that is too short.
    short = client.post(
        "/enquiries",
        data={
            "listing_type": "accommodation",
            "listing_id": str(accommodation.id),
            "message": "hi",
            "next_url": detail_url,
        },
        follow_redirects=False,
    )
    assert short.status_code == 303
    assert "enquiry_error=" in short.headers["location"]
    assert count_enquiries(email) == count_before

    # Pending (not approved) listing cannot receive enquiries.
    pending = client.post(
        "/enquiries",
        data={
            "listing_type": "accommodation",
            "listing_id": str(pending_accommodation.id),
            "message": valid_message,
            "next_url": detail_url,
        },
    )
    assert pending.status_code == 404
    assert count_enquiries(email) == count_before

    # A provider cannot use tourist enquiry endpoints.
    with provider_client("provider.stay@ghumna.test") as provider:
        blocked = provider.post(
            "/enquiries",
            data={
                "listing_type": "accommodation",
                "listing_id": str(accommodation.id),
                "message": valid_message,
                "next_url": detail_url,
            },
        )
        assert blocked.status_code == 403
        assert provider.get("/my/enquiries").status_code == 403


def test_provider_cannot_reply_to_other_providers_enquiry(client, tracker):
    register_tourist(client, tracker)
    service = get_tourism("Ilam Tea Trail Trekking Guide (Demo)")
    detail_url = f"/tourism-services/{service.id}"
    message = f"Can you guide a day walk? {uuid.uuid4().hex[:6]}"

    created = client.post(
        "/enquiries",
        data={
            "listing_type": "tourism",
            "listing_id": str(service.id),
            "message": message,
            "next_url": detail_url,
        },
        follow_redirects=False,
    )
    assert created.status_code == 303

    db = SessionLocal()
    try:
        enquiry_id = db.scalar(select(Enquiry.id).where(Enquiry.message == message))
        assert enquiry_id is not None
    finally:
        db.close()

    # provider.stay does not own this listing (provider.trails does).
    with provider_client("provider.stay@ghumna.test") as other_provider:
        inbox = other_provider.get("/provider/enquiries")
        assert inbox.status_code == 200
        assert message not in inbox.text

        reply = other_provider.post(
            f"/provider/enquiries/{enquiry_id}/reply",
            data={"response": "Trying to reply to another provider.", "status": "closed"},
        )
        assert reply.status_code == 404

    db = SessionLocal()
    try:
        enquiry = db.get(Enquiry, enquiry_id)
        assert enquiry.status == "pending"
        assert enquiry.provider_response is None
    finally:
        db.close()


# -------------------------------- Favourites ---------------------------------


def test_favourites_toggle_and_pages(client, tracker):
    accommodation = get_accommodation("Koshi Riverside Hotel (Demo)")
    pending = get_accommodation("Dhankuta Hill Guesthouse (Demo)")
    transport = get_transport("Koshi Tourist Bus (Demo)")
    detail_url = f"/accommodations/{accommodation.id}"

    # Guest sees login prompts.
    guest_page = client.get(detail_url)
    assert "Log in to save to favourites" in guest_page.text
    assert "Log in to send an enquiry" in guest_page.text
    guest_toggle = client.post(
        "/favourites/toggle",
        data={
            "listing_type": "accommodation",
            "listing_id": str(accommodation.id),
            "next_url": detail_url,
        },
        follow_redirects=False,
    )
    assert guest_toggle.status_code == 303
    assert guest_toggle.headers["location"].startswith("/login?next=")

    email = register_tourist(client, tracker)
    detail = client.get(detail_url)
    assert "Save to favourites" in detail.text

    # Save.
    saved = client.post(
        "/favourites/toggle",
        data={
            "listing_type": "accommodation",
            "listing_id": str(accommodation.id),
            "next_url": detail_url,
        },
        follow_redirects=False,
    )
    assert saved.status_code == 303
    assert saved.headers["location"] == detail_url
    assert "Remove from favourites" in client.get(detail_url).text

    db = SessionLocal()
    try:
        tourist = db.scalar(select(User).where(User.email == email))
        favourite = db.scalar(
            select(Favourite).where(Favourite.tourist_id == tourist.id)
        )
        assert favourite is not None
        assert favourite.accommodation_id == accommodation.id
    finally:
        db.close()

    favourites_page = client.get("/my/favourites")
    assert favourites_page.status_code == 200
    assert "Koshi Riverside Hotel (Demo)" in favourites_page.text

    # Remove.
    removed = client.post(
        "/favourites/toggle",
        data={
            "listing_type": "accommodation",
            "listing_id": str(accommodation.id),
            "next_url": "/my/favourites",
        },
        follow_redirects=False,
    )
    assert removed.status_code == 303
    empty_page = client.get("/my/favourites")
    assert "No favourites yet" in empty_page.text

    # Save a transport listing (different listing type).
    client.post(
        "/favourites/toggle",
        data={
            "listing_type": "transport",
            "listing_id": str(transport.id),
            "next_url": "/my/favourites",
        },
    )
    page = client.get("/my/favourites")
    assert "Koshi Tourist Bus (Demo)" in page.text
    assert "Koshi Riverside Hotel (Demo)" not in page.text

    # Unknown and pending listings cannot be saved.
    assert (
        client.post(
            "/favourites/toggle",
            data={"listing_type": "accommodation", "listing_id": "999999"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/favourites/toggle",
            data={
                "listing_type": "accommodation",
                "listing_id": str(pending.id),
            },
        ).status_code
        == 404
    )


# ---------------------------------- Reviews ----------------------------------


def test_review_create_duplicate_rating_and_provider_view(client, tracker):
    service = get_tourism("Ilam Tea Trail Trekking Guide (Demo)")
    detail_url = f"/tourism-services/{service.id}"

    guest = client.get(detail_url)
    assert "Log in as a tourist to review this listing." in guest.text

    email = register_tourist(client, tracker)
    page = client.get(detail_url)
    assert "Write a review" in page.text
    assert "Submit review" in page.text

    comment = "Very helpful and friendly guide."
    response = client.post(
        "/reviews",
        data={
            "listing_type": "tourism",
            "listing_id": str(service.id),
            "rating": "5",
            "comment": comment,
            "next_url": detail_url,
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "review=ok" in response.headers["location"]

    db = SessionLocal()
    try:
        tourist = db.scalar(select(User).where(User.email == email))
        review = db.scalar(select(Review).where(Review.tourist_id == tourist.id))
        assert review is not None
        assert review.tourism_service_id == service.id
        assert review.provider_id == service.provider_id
        assert review.rating == 5
        assert review.comment == comment
        assert review.moderation_status == "published"
    finally:
        db.close()

    # Detail page shows the review, average rating and the "already reviewed" state.
    after = client.get(detail_url, params={"review": "ok"})
    assert "Thank you. Your review was saved." in after.text
    assert comment in after.text
    assert "Test Tourist" in after.text
    assert "You have already reviewed this listing." in after.text
    assert "5.0" in after.text

    # Duplicate review is blocked.
    duplicate = client.post(
        "/reviews",
        data={
            "listing_type": "tourism",
            "listing_id": str(service.id),
            "rating": "4",
            "comment": "Second try",
            "next_url": detail_url,
        },
        follow_redirects=False,
    )
    assert duplicate.status_code == 303
    assert "review_error=" in duplicate.headers["location"]

    # Rating outside 1 to 5 is rejected.
    bad_rating = client.post(
        "/reviews",
        data={
            "listing_type": "tourism",
            "listing_id": str(service.id),
            "rating": "9",
            "next_url": detail_url,
        },
        follow_redirects=False,
    )
    assert bad_rating.status_code == 303
    assert "review_error=" in bad_rating.headers["location"]

    db = SessionLocal()
    try:
        tourist = db.scalar(select(User).where(User.email == email))
        count = db.scalar(
            select(func.count()).select_from(Review).where(Review.tourist_id == tourist.id)
        )
        assert count == 1
    finally:
        db.close()

    # Public API shows the real average and count.
    api = client.get(f"/api/v1/tourism-services/{service.id}").json()
    assert api["rating"] == {"average": 5.0, "count": 1}

    # The provider sees the review on the listing edit page.
    with provider_client("provider.trails@ghumna.test") as provider:
        edit_page = provider.get(f"/provider/tourism/{service.id}/edit")
        assert edit_page.status_code == 200
        assert comment in edit_page.text
        assert "Reviews" in edit_page.text

        # A provider account cannot write reviews.
        blocked = provider.post(
            "/reviews",
            data={
                "listing_type": "tourism",
                "listing_id": str(service.id),
                "rating": "1",
                "next_url": detail_url,
            },
        )
        assert blocked.status_code == 403
