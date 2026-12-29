"""Tests for the homepage, public listing pages, filters, pagination and API."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.main import app
from app.models import (
    Accommodation,
    District,
    Review,
    ServiceCategory,
    TourismService,
    TransportService,
    User,
)

PENDING_NAME = "Dhankuta Hill Guesthouse (Demo)"


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def lookup() -> dict:
    """Ids of seeded rows used in the public tests."""
    db = SessionLocal()
    try:
        def district(name):
            return db.scalar(select(District).where(District.name == name)).id

        def category(slug):
            return db.scalar(
                select(ServiceCategory).where(ServiceCategory.slug == slug)
            ).id

        return {
            "morang": district("Morang"),
            "sunsari": district("Sunsari"),
            "ilam": district("Ilam"),
            "dhankuta": district("Dhankuta"),
            "sankhuwasabha": district("Sankhuwasabha"),
            "resort": category("resort"),
            "tour_guide": category("tour-guide"),
            "restaurant": category("restaurant"),
            "jeep": category("jeep"),
            "tourist_bus": category("tourist-bus"),
        }
    finally:
        db.close()


def accommodation_id(name: str) -> int:
    db = SessionLocal()
    try:
        return db.scalar(select(Accommodation.id).where(Accommodation.name == name))
    finally:
        db.close()


# --------------------------------- Homepage ----------------------------------


def test_home_page_shows_sections_and_only_approved_listings(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.text

    for text in (
        "Find local tourism services in Nepal",
        "Featured destinations",
        "Popular hotels and resorts",
        "Recommended homestays",
        "Local transportation",
        "Browse by category",
        "How ghumna_jum works",
    ):
        assert text in body

    assert "Ilam Tea Garden Resort (Demo)" in body
    assert "Solukhumbu Village Homestay (Demo)" in body
    assert "Koshi Tourist Bus (Demo)" in body
    # Pending listing must not be visible on public pages.
    assert PENDING_NAME not in body


# --------------------------- Accommodation API -------------------------------


def test_accommodation_api_filters(client):
    ids = lookup()

    response = client.get("/api/v1/accommodations")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 5
    assert data["page"] == 1
    assert data["per_page"] == 9
    names = [item["name"] for item in data["items"]]
    assert PENDING_NAME not in names
    assert all(item["rating"]["count"] >= 0 for item in data["items"])

    # Keyword in name or district.
    data = client.get("/api/v1/accommodations", params={"q": "Ilam"}).json()
    assert data["total"] == 1
    assert data["items"][0]["name"] == "Ilam Tea Garden Resort (Demo)"

    # District filter.
    data = client.get(
        "/api/v1/accommodations", params={"district_id": ids["sunsari"]}
    ).json()
    names = [item["name"] for item in data["items"]]
    assert "Dharan Budget Stay (Demo)" in names
    assert "Ilam Tea Garden Resort (Demo)" not in names

    # Type filter.
    data = client.get(
        "/api/v1/accommodations", params={"category_id": ids["resort"]}
    ).json()
    assert [item["name"] for item in data["items"]] == ["Ilam Tea Garden Resort (Demo)"]

    # Price range overlap: 4500-9000 and 3500-6500 overlap, 1500-2500 does not.
    data = client.get(
        "/api/v1/accommodations", params={"min_price": 4000, "max_price": 5000}
    ).json()
    names = [item["name"] for item in data["items"]]
    assert "Ilam Tea Garden Resort (Demo)" in names
    assert "Koshi Riverside Hotel (Demo)" in names
    assert "Dharan Budget Stay (Demo)" not in names

    # Every selected facility must be present.
    data = client.get(
        "/api/v1/accommodations",
        params=[("facility", "Wi-Fi"), ("facility", "Restaurant")],
    ).json()
    names = [item["name"] for item in data["items"]]
    assert "Koshi Riverside Hotel (Demo)" in names
    assert "Ilam Tea Garden Resort (Demo)" in names
    assert "Dharan Budget Stay (Demo)" not in names

    # Homestays only.
    data = client.get("/api/v1/accommodations", params={"homestay_only": True}).json()
    names = [item["name"] for item in data["items"]]
    assert set(names) == {
        "Solukhumbu Village Homestay (Demo)",
        "Panchthar Community Homestay (Demo)",
    }
    assert all(item["is_homestay"] for item in data["items"])

    # Sorting by lowest price.
    data = client.get("/api/v1/accommodations", params={"sort": "price_low"}).json()
    prices = [float(item["price_min"]) for item in data["items"] if item["price_min"]]
    assert prices == sorted(prices)

    # Pagination and page clamping.
    page1 = client.get("/api/v1/accommodations", params={"per_page": 2, "page": 1}).json()
    page2 = client.get("/api/v1/accommodations", params={"per_page": 2, "page": 2}).json()
    assert len(page1["items"]) == 2
    assert page1["total_pages"] >= 3
    assert {i["id"] for i in page1["items"]}.isdisjoint({i["id"] for i in page2["items"]})
    beyond = client.get("/api/v1/accommodations", params={"per_page": 2, "page": 99}).json()
    assert beyond["page"] == beyond["total_pages"]

    # Bad query values are rejected.
    assert client.get("/api/v1/accommodations", params={"min_rating": 9}).status_code == 422
    assert client.get("/api/v1/accommodations", params={"sort": "cheap"}).status_code == 422


def test_accommodation_detail_api_hides_pending_listing(client):
    approved_id = accommodation_id("Koshi Riverside Hotel (Demo)")
    pending_id = accommodation_id(PENDING_NAME)

    response = client.get(f"/api/v1/accommodations/{approved_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Koshi Riverside Hotel (Demo)"
    assert body["category"] == "Three-star hotel"
    assert body["district"] == "Morang"
    assert body["municipality"] == "Biratnagar"
    assert body["is_homestay"] is False
    assert len(body["rooms"]) == 3
    assert "Wi-Fi" in body["facilities"]
    assert body["provider"]["contact_email"] == "provider.stay@ghumna.test"
    assert body["images"] == []
    assert body["rating"] == {"average": None, "count": 0}

    assert client.get(f"/api/v1/accommodations/{pending_id}").status_code == 404
    assert client.get("/api/v1/accommodations/999999").status_code == 404


# ----------------------------- Transport API ---------------------------------


def test_transport_api_filters(client):
    ids = lookup()

    # Origin district uses the routes table.
    data = client.get(
        "/api/v1/transport", params={"origin_district_id": ids["morang"]}
    ).json()
    names = [item["title"] for item in data["items"]]
    assert "Koshi Tourist Bus (Demo)" in names
    assert "Koshi Airport Taxi (Demo)" in names
    assert "Himalayan Jeep Service (Demo)" not in names

    # Destination district.
    data = client.get(
        "/api/v1/transport", params={"destination_district_id": ids["sankhuwasabha"]}
    ).json()
    assert [item["title"] for item in data["items"]] == ["Himalayan Jeep Service (Demo)"]

    # Type filter.
    data = client.get(
        "/api/v1/transport", params={"category_id": ids["jeep"]}
    ).json()
    assert [item["title"] for item in data["items"]] == ["Himalayan Jeep Service (Demo)"]

    # Capacity filter.
    data = client.get("/api/v1/transport", params={"min_capacity": 10}).json()
    assert [item["title"] for item in data["items"]] == ["Koshi Tourist Bus (Demo)"]

    # Keyword and provider name search.
    data = client.get("/api/v1/transport", params={"q": "jeep"}).json()
    assert [item["title"] for item in data["items"]] == ["Himalayan Jeep Service (Demo)"]
    data = client.get("/api/v1/transport", params={"provider": "Koshi Rides"}).json()
    assert data["total"] == 3

    # Sorting.
    data = client.get("/api/v1/transport", params={"sort": "price_low"}).json()
    prices = [float(item["price_min"]) for item in data["items"] if item["price_min"]]
    assert prices == sorted(prices)

    # Detail with routes.
    bus_id = data and client.get(
        "/api/v1/transport", params={"category_id": ids["tourist_bus"]}
    ).json()["items"][0]["id"]
    detail = client.get(f"/api/v1/transport/{bus_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["title"] == "Koshi Tourist Bus (Demo)"
    assert len(body["routes"]) == 2
    assert body["routes"][0]["origin_name"] == "Biratnagar"
    assert body["provider"]["business_name"] == "Koshi Rides (Demo)"
    assert client.get("/api/v1/transport/999999").status_code == 404


# ------------------------------ Tourism API ----------------------------------


def test_tourism_api_filters(client):
    ids = lookup()

    data = client.get(
        "/api/v1/tourism-services", params={"category_id": ids["tour_guide"]}
    ).json()
    assert [item["name"] for item in data["items"]] == ["Dhankuta City Walk Guide (Demo)"]

    data = client.get(
        "/api/v1/tourism-services", params={"district_id": ids["dhankuta"]}
    ).json()
    assert data["total"] == 4

    data = client.get("/api/v1/tourism-services", params={"q": "tea"}).json()
    assert [item["name"] for item in data["items"]] == [
        "Ilam Tea Trail Trekking Guide (Demo)"
    ]

    data = client.get("/api/v1/tourism-services", params={"max_price": 3000}).json()
    names = [item["name"] for item in data["items"]]
    assert "Dhankuta City Walk Guide (Demo)" in names
    assert "Ilam Tea Trail Trekking Guide (Demo)" not in names

    item_id = data["items"][0]["id"]
    detail = client.get(f"/api/v1/tourism-services/{item_id}")
    assert detail.status_code == 200
    assert detail.json()["provider"]["business_name"] == "Koshi Trails (Demo)"
    assert client.get("/api/v1/tourism-services/999999").status_code == 404


# ------------------------- Ratings from real reviews --------------------------


def test_min_rating_filter_uses_published_reviews(client):
    db = SessionLocal()
    created_ids: list[int] = []
    try:
        tourist = db.scalar(select(User).where(User.email == "tourist@ghumna.test"))
        # A second user, so the same tourist does not review one listing twice.
        second_user = db.scalar(select(User).where(User.email == "admin@ghumna.test"))
        good = db.scalar(
            select(Accommodation).where(Accommodation.name == "Dharan Budget Stay (Demo)")
        )
        other = db.scalar(
            select(Accommodation).where(
                Accommodation.name == "Ilam Tea Garden Resort (Demo)"
            )
        )
        # One published 5-star review and one published + one hidden review for another.
        reviews = [
            Review(
                tourist_id=tourist.id,
                provider_id=good.provider_id,
                accommodation_id=good.id,
                rating=5,
                comment="Great value (test)",
                moderation_status="published",
            ),
            Review(
                tourist_id=tourist.id,
                provider_id=other.provider_id,
                accommodation_id=other.id,
                rating=3,
                comment="Okay stay (test)",
                moderation_status="published",
            ),
            Review(
                tourist_id=second_user.id,
                provider_id=other.provider_id,
                accommodation_id=other.id,
                rating=1,
                comment="Hidden review (test)",
                moderation_status="hidden",
            ),
        ]
        good_id, other_id = good.id, other.id
        db.add_all(reviews)
        db.commit()
        created_ids = [review.id for review in reviews]
    finally:
        db.close()

    try:
        data = client.get("/api/v1/accommodations", params={"min_rating": 4}).json()
        names = [item["name"] for item in data["items"]]
        assert "Dharan Budget Stay (Demo)" in names
        assert "Ilam Tea Garden Resort (Demo)" not in names

        good_detail = client.get(f"/api/v1/accommodations/{good_id}").json()
        assert good_detail["rating"] == {"average": 5.0, "count": 1}

        # The hidden 1-star review must not change the average.
        other_detail = client.get(f"/api/v1/accommodations/{other_id}").json()
        assert other_detail["rating"] == {"average": 3.0, "count": 1}

        # Highest rated sort puts the 5.0 listing first.
        sorted_data = client.get(
            "/api/v1/accommodations", params={"sort": "rating"}
        ).json()
        assert sorted_data["items"][0]["name"] == "Dharan Budget Stay (Demo)"
    finally:
        db = SessionLocal()
        try:
            for review_id in created_ids:
                review = db.get(Review, review_id)
                if review is not None:
                    db.delete(review)
            db.commit()
        finally:
            db.close()


# ------------------------------- Public pages --------------------------------


def test_accommodation_pages_render_and_filter(client):
    listing = client.get("/accommodations")
    assert listing.status_code == 200
    assert "Dharan Budget Stay (Demo)" in listing.text
    assert PENDING_NAME not in listing.text

    filtered = client.get("/accommodations", params={"q": "Ilam"})
    assert "Ilam Tea Garden Resort (Demo)" in filtered.text
    assert "Dharan Budget Stay (Demo)" not in filtered.text

    empty = client.get("/accommodations", params={"q": "zzzzzz"})
    assert empty.status_code == 200
    assert "No accommodation found" in empty.text

    homestays = client.get("/homestays")
    assert homestays.status_code == 200
    assert "Solukhumbu Village Homestay (Demo)" in homestays.text
    assert "Koshi Riverside Hotel (Demo)" not in homestays.text

    approved_id = accommodation_id("Koshi Riverside Hotel (Demo)")
    pending_id = accommodation_id(PENDING_NAME)
    detail = client.get(f"/accommodations/{approved_id}")
    assert detail.status_code == 200
    assert "Koshi Riverside Hotel (Demo)" in detail.text
    assert "Standard Room" in detail.text
    assert "Contact provider" in detail.text
    assert "provider.stay@ghumna.test" in detail.text
    assert "No reviews yet." in detail.text
    assert client.get(f"/accommodations/{pending_id}").status_code == 404


def test_transport_and_tourism_pages_render(client):
    ids = lookup()

    transport = client.get("/transport", params={"origin_district_id": ids["morang"]})
    assert transport.status_code == 200
    assert "Koshi Tourist Bus (Demo)" in transport.text
    assert "Himalayan Jeep Service (Demo)" not in transport.text

    empty = client.get("/transport", params={"q": "spaceship"})
    assert "No transport service found" in empty.text

    db = SessionLocal()
    try:
        bus_id = db.scalar(
            select(TransportService.id).where(
                TransportService.title == "Koshi Tourist Bus (Demo)"
            )
        )
        guide_id = db.scalar(
            select(TourismService.id).where(
                TourismService.name == "Dhankuta City Walk Guide (Demo)"
            )
        )
    finally:
        db.close()

    bus_detail = client.get(f"/transport/{bus_id}")
    assert bus_detail.status_code == 200
    assert "Koshi Tourist Bus (Demo)" in bus_detail.text
    assert "Biratnagar" in bus_detail.text
    assert "Contact provider" in bus_detail.text

    tourism = client.get("/tourism-services", params={"category_id": ids["restaurant"]})
    assert tourism.status_code == 200
    assert "Koshi Kitchen Restaurant (Demo)" in tourism.text
    assert "Dhankuta City Walk Guide (Demo)" not in tourism.text

    guide_detail = client.get(f"/tourism-services/{guide_id}")
    assert guide_detail.status_code == 200
    assert "Dhankuta City Walk Guide (Demo)" in guide_detail.text
    assert "Contact provider" in guide_detail.text


def test_cross_type_search_page(client):
    response = client.get("/search", params={"q": "Ilam"})
    assert response.status_code == 200
    assert "Ilam Tea Garden Resort (Demo)" in response.text
    assert "Ilam Tea Trail Trekking Guide (Demo)" in response.text
    assert "View all" in response.text

    none = client.get("/search", params={"q": "zzzzzz"})
    assert none.status_code == 200
    assert "No results found" in none.text

    empty = client.get("/search")
    assert empty.status_code == 200
    assert "Type a place, service or provider name" in empty.text
