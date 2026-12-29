"""Tests for the provider dashboard statistics and the administrator area."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.database import SessionLocal
from app.main import app
from app.models import (
    Accommodation,
    District,
    Municipality,
    ProviderApproval,
    Review,
    ServiceCategory,
    ServiceProvider,
    TourismService,
    User,
)

PASSWORD = "Testpass1"


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def tracker():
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


def new_email(tracker, prefix: str = "user") -> str:
    email = f"{prefix}.{uuid.uuid4().hex[:10]}@ghumna.test"
    tracker["emails"].append(email)
    return email


def reference_ids() -> dict:
    db = SessionLocal()
    try:
        return {
            "accommodation_root": db.scalar(
                select(ServiceCategory.id).where(ServiceCategory.slug == "accommodation")
            ),
            "hotel_type": db.scalar(
                select(ServiceCategory.id).where(
                    ServiceCategory.slug == "three-star-hotel"
                )
            ),
            "tourism_root": db.scalar(
                select(ServiceCategory.id).where(
                    ServiceCategory.slug == "tourism-services"
                )
            ),
            "guide_type": db.scalar(
                select(ServiceCategory.id).where(ServiceCategory.slug == "tour-guide")
            ),
            "province_id": db.scalar(select(District.province_id).where(District.name == "Sunsari")),
            "district_id": db.scalar(select(District.id).where(District.name == "Sunsari")),
            "municipality_id": db.scalar(
                select(Municipality.id).where(Municipality.name == "Dharan")
            ),
        }
    finally:
        db.close()


def admin_client() -> TestClient:
    client = TestClient(app)
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@ghumna.test", "password": "Demo@1234"},
    )
    assert response.status_code == 200
    return client


def register_user(client, tracker, role: str = "tourist") -> str:
    email = new_email(tracker, role)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"Test {role.title()}",
            "email": email,
            "password": PASSWORD,
            "role": role,
        },
    )
    assert response.status_code == 201
    return email


def create_pending_provider(client, tracker) -> dict:
    """Register a provider and create a profile that waits for approval."""
    ids = reference_ids()
    email = register_user(client, tracker, "provider")
    profile = client.post(
        "/api/v1/provider/profile",
        json={
            "business_name": "Admin Test Stay (Demo)",
            "category_id": ids["accommodation_root"],
            "contact_email": email,
            "contact_phone": "+977-00-0000010",
            "province_id": ids["province_id"],
            "district_id": ids["district_id"],
            "municipality_id": ids["municipality_id"],
        },
    )
    assert profile.status_code == 201
    return {"email": email, "provider_id": profile.json()["id"], **ids}


def approve_provider_in_db(provider_id: int) -> None:
    db = SessionLocal()
    try:
        provider = db.get(ServiceProvider, provider_id)
        provider.approval_status = "approved"
        db.commit()
    finally:
        db.close()


def get_user_id(email: str) -> int:
    db = SessionLocal()
    try:
        return db.scalar(select(User.id).where(User.email == email))
    finally:
        db.close()


# ------------------------------ Access and dashboard ------------------------


def test_admin_pages_role_checks_and_dashboard(client, tracker):
    # Guest is sent to login.
    guest = client.get("/admin/", follow_redirects=False)
    assert guest.status_code == 303
    assert guest.headers["location"].startswith("/login?next=")

    # Tourist gets 403 on every admin page and action.
    register_user(client, tracker, "tourist")
    assert client.get("/admin/").status_code == 403
    assert client.get("/admin/providers").status_code == 403
    assert client.get("/admin/listings").status_code == 403
    assert client.get("/admin/reviews").status_code == 403
    assert client.get("/admin/users").status_code == 403
    assert client.post("/admin/users/1/toggle-active").status_code == 403

    with admin_client() as admin:
        dashboard = admin.get("/admin/")
        assert dashboard.status_code == 200
        for text in (
            "Admin dashboard",
            "Registered users",
            "Service providers",
            "Total listings",
            "Accommodation listings",
            "Transport listings",
            "Tourism service listings",
            "Listings by type",
            "Accommodation by district",
            "Latest enquiries",
        ):
            assert text in dashboard.text

        for path in (
            "/admin/providers",
            "/admin/listings",
            "/admin/reviews",
            "/admin/users",
        ):
            assert admin.get(path).status_code == 200

        # Dashboard numbers match the database.
        db = SessionLocal()
        try:
            total_users = db.scalar(select(func.count()).select_from(User))
            total_providers = db.scalar(select(func.count()).select_from(ServiceProvider))
            total_listings = (
                db.scalar(select(func.count()).select_from(Accommodation))
                + db.scalar(select(func.count()).select_from(TourismService))
            )
            pending_providers = db.scalar(
                select(func.count())
                .select_from(ServiceProvider)
                .where(ServiceProvider.approval_status == "pending")
            )
        finally:
            db.close()
        assert f'<div class="h4 mb-0">{total_users}</div>' in dashboard.text
        assert f'<div class="h4 mb-0">{total_providers}</div>' in dashboard.text
        assert f"{pending_providers} pending approval" in dashboard.text
        # The seeded pending provider appears on the pending filter page.
        pending_page = admin.get("/admin/providers", params={"status": "pending"})
        assert "Ilam Homestay Network (Demo)" in pending_page.text
        assert total_listings >= 9


# ---------------------------- Provider approvals ----------------------------


def test_admin_provider_approval_flow(client, tracker):
    info = create_pending_provider(client, tracker)
    provider_id = info["provider_id"]
    admin_id = get_user_id("admin@ghumna.test")

    with admin_client() as admin:
        pending_page = admin.get("/admin/providers", params={"status": "pending"})
        assert "Admin Test Stay (Demo)" in pending_page.text

        # Reject with remarks.
        reject = admin.post(
            f"/admin/providers/{provider_id}/decision",
            data={
                "action": "reject",
                "remarks": "Please add a working phone number.",
                "next_url": "/admin/providers?status=pending",
            },
            follow_redirects=False,
        )
        assert reject.status_code == 303
        assert "done=1" in reject.headers["location"]

        db = SessionLocal()
        try:
            provider = db.get(ServiceProvider, provider_id)
            assert provider.approval_status == "rejected"
            assert provider.approved_at is None
            approval = db.scalar(
                select(ProviderApproval).where(
                    ProviderApproval.provider_id == provider_id
                )
            )
            assert approval.action == "rejected"
            assert approval.admin_id == admin_id
            assert approval.remarks == "Please add a working phone number."
        finally:
            db.close()

        # The provider sees the rejected state.
        with TestClient(app) as provider_client:
            login = provider_client.post(
                "/api/v1/auth/login",
                json={"email": info["email"], "password": PASSWORD},
            )
            assert login.status_code == 200
            home = provider_client.get("/provider/")
            assert "was rejected" in home.text
            blocked = provider_client.get(
                "/provider/accommodations/new", follow_redirects=False
            )
            assert blocked.status_code == 303

        # Approve the provider.
        approve = admin.post(
            f"/admin/providers/{provider_id}/decision",
            data={
                "action": "approve",
                "remarks": "Approved after review.",
                "next_url": "/admin/providers?status=pending",
            },
            follow_redirects=False,
        )
        assert approve.status_code == 303

        db = SessionLocal()
        try:
            db.expire_all()
            provider = db.get(ServiceProvider, provider_id)
            assert provider.approval_status == "approved"
            assert provider.approved_at is not None
            approvals = list(
                db.scalars(
                    select(ProviderApproval)
                    .where(ProviderApproval.provider_id == provider_id)
                    .order_by(ProviderApproval.id)
                )
            )
            assert [row.action for row in approvals] == ["rejected", "approved"]
        finally:
            db.close()

        approved_page = admin.get("/admin/providers", params={"status": "approved"})
        assert "Admin Test Stay (Demo)" in approved_page.text

        # The approved provider can open the new listing form.
        with TestClient(app) as provider_client:
            provider_client.post(
                "/api/v1/auth/login",
                json={"email": info["email"], "password": PASSWORD},
            )
            assert provider_client.get("/provider/accommodations/new").status_code == 200

        # Unknown provider and bad action.
        assert (
            admin.post("/admin/providers/999999/decision", data={"action": "approve"})
        ).status_code == 404
        bad = admin.post(
            f"/admin/providers/{provider_id}/decision",
            data={"action": "delete", "next_url": "/admin/providers"},
            follow_redirects=False,
        )
        assert bad.status_code == 303
        assert "error=" in bad.headers["location"]


# ----------------------------- Listing approvals -----------------------------


def test_admin_listing_approval_flow(client, tracker):
    info = create_pending_provider(client, tracker)
    provider_id = info["provider_id"]
    approve_provider_in_db(provider_id)
    admin_id = get_user_id("admin@ghumna.test")

    # Provider adds one accommodation and one tourism service.
    create = client.post(
        "/provider/accommodations/new",
        data={
            "name": "Admin Test Hotel (Demo)",
            "category_id": str(info["hotel_type"]),
            "district_id": str(info["district_id"]),
            "price_min": "2000",
            "price_max": "4000",
            "room_row_type": ["Standard Room"],
            "room_row_capacity": ["2"],
            "room_row_price": ["2000"],
        },
        follow_redirects=False,
    )
    assert create.status_code == 303

    create_tourism = client.post(
        "/provider/tourism/new",
        data={
            "name": "Admin Test Guide (Demo)",
            "category_id": str(info["guide_type"]),
            "price": "2000",
            "price_unit": "per day",
        },
        follow_redirects=False,
    )
    assert create_tourism.status_code == 303

    db = SessionLocal()
    try:
        accommodation_id = db.scalar(
            select(Accommodation.id).where(Accommodation.provider_id == provider_id)
        )
        tourism_id = db.scalar(
            select(TourismService.id).where(TourismService.provider_id == provider_id)
        )
    finally:
        db.close()

    # Pending listings are not public.
    assert client.get(f"/accommodations/{accommodation_id}").status_code == 404
    assert client.get(f"/api/v1/accommodations/{accommodation_id}").status_code == 404

    with admin_client() as admin:
        pending = admin.get("/admin/listings", params={"status": "pending"})
        assert pending.status_code == 200
        assert "Admin Test Hotel (Demo)" in pending.text
        assert "Admin Test Guide (Demo)" in pending.text

        only_tourism = admin.get(
            "/admin/listings", params={"status": "pending", "type": "tourism"}
        )
        assert "Admin Test Guide (Demo)" in only_tourism.text
        assert "Admin Test Hotel (Demo)" not in only_tourism.text

        # Rejection without a note is refused.
        no_note = admin.post(
            f"/admin/listings/accommodation/{accommodation_id}/decision",
            data={
                "action": "reject",
                "note": "",
                "next_url": "/admin/listings?status=pending",
            },
            follow_redirects=False,
        )
        assert no_note.status_code == 303
        assert "error=" in no_note.headers["location"]

        db = SessionLocal()
        try:
            assert db.get(Accommodation, accommodation_id).status == "pending"
        finally:
            db.close()

        # Reject with a note for the provider.
        reject = admin.post(
            f"/admin/listings/accommodation/{accommodation_id}/decision",
            data={
                "action": "reject",
                "note": "Please add real photographs.",
                "next_url": "/admin/listings?status=pending",
            },
            follow_redirects=False,
        )
        assert reject.status_code == 303

        db = SessionLocal()
        try:
            db.expire_all()
            listing = db.get(Accommodation, accommodation_id)
            assert listing.status == "rejected"
            assert listing.admin_note == "Please add real photographs."
            assert listing.reviewed_by_id == admin_id
            assert listing.reviewed_at is not None
        finally:
            db.close()

        # The provider sees the rejected listing and the admin note on their dashboard.
        home = client.get("/provider/")
        assert "Admin Test Hotel (Demo)" in home.text
        assert "Please add real photographs." in home.text

        rejected_page = admin.get("/admin/listings", params={"status": "rejected"})
        assert "Please add real photographs." in rejected_page.text

        # Approve the accommodation.
        approve = admin.post(
            f"/admin/listings/accommodation/{accommodation_id}/decision",
            data={
                "action": "approve",
                "note": "",
                "next_url": "/admin/listings?status=pending",
            },
            follow_redirects=False,
        )
        assert approve.status_code == 303

        db = SessionLocal()
        try:
            db.expire_all()
            listing = db.get(Accommodation, accommodation_id)
            assert listing.status == "approved"
            assert listing.admin_note is None
        finally:
            db.close()

        # The listing is now public.
        assert client.get(f"/accommodations/{accommodation_id}").status_code == 200
        api = client.get(f"/api/v1/accommodations/{accommodation_id}")
        assert api.status_code == 200
        assert api.json()["name"] == "Admin Test Hotel (Demo)"
        search = client.get("/accommodations", params={"q": "Admin Test Hotel"})
        assert "Admin Test Hotel (Demo)" in search.text

        # Approve the tourism listing through the same admin route.
        approve_tourism = admin.post(
            f"/admin/listings/tourism/{tourism_id}/decision",
            data={"action": "approve", "next_url": "/admin/listings?status=pending"},
            follow_redirects=False,
        )
        assert approve_tourism.status_code == 303
        db = SessionLocal()
        try:
            assert db.get(TourismService, tourism_id).status == "approved"
        finally:
            db.close()
        assert client.get(f"/tourism-services/{tourism_id}").status_code == 200

        # Unknown listing and unknown type give 404.
        assert (
            admin.post(
                "/admin/listings/accommodation/999999/decision",
                data={"action": "approve"},
            ).status_code
            == 404
        )
        assert (
            admin.post(
                "/admin/listings/spaceship/1/decision",
                data={"action": "approve"},
            ).status_code
            == 404
        )


# ----------------------------- Review moderation -----------------------------


def test_admin_review_moderation(client, tracker):
    register_user(client, tracker, "tourist")
    db = SessionLocal()
    try:
        service = db.scalar(
            select(TourismService).where(
                TourismService.name == "Ilam Tea Trail Trekking Guide (Demo)"
            )
        )
        service_id = service.id
    finally:
        db.close()

    comment = f"Moderation test review {uuid.uuid4().hex[:6]}"
    created = client.post(
        "/reviews",
        data={
            "listing_type": "tourism",
            "listing_id": str(service_id),
            "rating": "4",
            "comment": comment,
            "next_url": f"/tourism-services/{service_id}",
        },
        follow_redirects=False,
    )
    assert created.status_code == 303

    db = SessionLocal()
    try:
        review_id = db.scalar(select(Review.id).where(Review.comment == comment))
        assert review_id is not None
    finally:
        db.close()

    detail_url = f"/tourism-services/{service_id}"
    assert comment in client.get(detail_url).text
    api = client.get(f"/api/v1/tourism-services/{service_id}").json()
    assert api["rating"]["count"] >= 1

    with admin_client() as admin:
        all_reviews = admin.get("/admin/reviews")
        assert all_reviews.status_code == 200
        assert comment in all_reviews.text

        # Hide the review.
        hide = admin.post(
            f"/admin/reviews/{review_id}/moderation",
            data={"action": "hide", "next_url": "/admin/reviews?status=published"},
            follow_redirects=False,
        )
        assert hide.status_code == 303
        assert "done=1" in hide.headers["location"]

        db = SessionLocal()
        try:
            assert db.get(Review, review_id).moderation_status == "hidden"
        finally:
            db.close()

        # Hidden review is not shown on the public page and does not count.
        hidden_detail = client.get(detail_url)
        assert comment not in hidden_detail.text
        assert "No reviews yet." in hidden_detail.text
        api = client.get(f"/api/v1/tourism-services/{service_id}").json()
        assert api["rating"] == {"average": None, "count": 0}
        hidden_admin = admin.get("/admin/reviews", params={"status": "hidden"})
        assert comment in hidden_admin.text

        # Publish the review again.
        publish = admin.post(
            f"/admin/reviews/{review_id}/moderation",
            data={"action": "publish", "next_url": "/admin/reviews?status=hidden"},
            follow_redirects=False,
        )
        assert publish.status_code == 303

        db = SessionLocal()
        try:
            assert db.get(Review, review_id).moderation_status == "published"
        finally:
            db.close()
        assert comment in client.get(detail_url).text
        api = client.get(f"/api/v1/tourism-services/{service_id}").json()
        assert api["rating"]["count"] == 1
        assert api["rating"]["average"] == 4.0

        # Unknown review and non-admin are handled.
        assert (
            admin.post(
                "/admin/reviews/999999/moderation", data={"action": "hide"}
            ).status_code
            == 404
        )
        assert client.post(
            f"/admin/reviews/{review_id}/moderation", data={"action": "hide"}
        ).status_code == 403


# ------------------------------ User management ------------------------------


def test_admin_user_management(client, tracker):
    email = register_user(client, tracker, "tourist")
    user_id = get_user_id(email)

    with admin_client() as admin:
        search = admin.get("/admin/users", params={"q": email})
        assert search.status_code == 200
        assert email in search.text
        assert "Test Tourist" in search.text

        # Deactivate the user.
        off = admin.post(
            f"/admin/users/{user_id}/toggle-active",
            data={"next_url": f"/admin/users?q={email}"},
            follow_redirects=False,
        )
        assert off.status_code == 303
        assert "done=1" in off.headers["location"]

        db = SessionLocal()
        try:
            assert db.get(User, user_id).is_active is False
        finally:
            db.close()

        # A deactivated user cannot log in.
        with TestClient(app) as other:
            login = other.post(
                "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
            )
            assert login.status_code == 401

        # Activate the user again.
        on = admin.post(
            f"/admin/users/{user_id}/toggle-active",
            data={"next_url": "/admin/users"},
            follow_redirects=False,
        )
        assert on.status_code == 303
        db = SessionLocal()
        try:
            assert db.get(User, user_id).is_active is True
        finally:
            db.close()
        with TestClient(app) as other:
            login = other.post(
                "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
            )
            assert login.status_code == 200

        # An admin cannot deactivate their own account.
        admin_id = get_user_id("admin@ghumna.test")
        self_off = admin.post(
            f"/admin/users/{admin_id}/toggle-active",
            data={"next_url": "/admin/users"},
            follow_redirects=False,
        )
        assert self_off.status_code == 303
        assert "error=" in self_off.headers["location"]
        db = SessionLocal()
        try:
            assert db.get(User, admin_id).is_active is True
        finally:
            db.close()

        assert (
            admin.post("/admin/users/999999/toggle-active").status_code == 404
        )


# ------------------------------ Provider dashboard --------------------------


def test_provider_dashboard_shows_real_stats(client, tracker):
    info = create_pending_provider(client, tracker)
    provider_id = info["provider_id"]
    approve_provider_in_db(provider_id)

    # Add an accommodation listing for this provider.
    created = client.post(
        "/provider/accommodations/new",
        data={
            "name": "Stats Test Hotel (Demo)",
            "category_id": str(info["hotel_type"]),
            "district_id": str(info["district_id"]),
            "room_row_type": ["Standard Room"],
            "room_row_capacity": ["2"],
            "room_row_price": ["1500"],
        },
        follow_redirects=False,
    )
    assert created.status_code == 303

    db = SessionLocal()
    try:
        accommodation = db.scalar(
            select(Accommodation).where(Accommodation.provider_id == provider_id)
        )
        accommodation_id = accommodation.id
        # Simulate the admin approval, so the listing can receive enquiries and reviews.
        accommodation.status = "approved"
        db.commit()
    finally:
        db.close()

    # A tourist sends an enquiry and a review to the listing.
    message = f"Stats test enquiry {uuid.uuid4().hex[:6]}"
    comment = f"Stats test review {uuid.uuid4().hex[:6]}"
    with TestClient(app) as tourist:
        register_user(tourist, tracker, "tourist")
        detail_url = f"/accommodations/{accommodation_id}"
        enquiry = tourist.post(
            "/enquiries",
            data={
                "listing_type": "accommodation",
                "listing_id": str(accommodation_id),
                "message": message,
                "next_url": detail_url,
            },
            follow_redirects=False,
        )
        assert enquiry.status_code == 303
        review = tourist.post(
            "/reviews",
            data={
                "listing_type": "accommodation",
                "listing_id": str(accommodation_id),
                "rating": "5",
                "comment": comment,
                "next_url": detail_url,
            },
            follow_redirects=False,
        )
        assert review.status_code == 303

    home = client.get("/provider/")
    assert home.status_code == 200
    for text in (
        "Total listings",
        "Pending listings",
        "Approved listings",
        "Total enquiries",
        "Average rating",
        "Recent customer enquiries",
        "Stats Test Hotel (Demo)",
        message,
        "5.0",
        "1 review",
    ):
        assert text in home.text

    # One listing, approved, one enquiry pending reply.
    assert '<div class="small text-muted">Total listings</div>\n                    <div class="h4 mb-0">1</div>' in home.text
    assert '<div class="small text-muted">Approved listings</div>\n                    <div class="h4 mb-0">1</div>' in home.text
    assert '<div class="small text-muted">Total enquiries</div>\n                    <div class="h4 mb-0">1</div>' in home.text
    assert "1 pending reply" in home.text
