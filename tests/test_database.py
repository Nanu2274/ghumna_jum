"""Checks for the database schema and seed data.

Each test runs inside a transaction that is rolled back at the end, so the
real database is not changed.
"""

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import engine
from app.models import Accommodation, District, Province, Review, User
from scripts.seed import seed_geography


@pytest.fixture
def db_session():
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


def get_review_target(db: Session):
    """Return one seeded tourist and one seeded approved accommodation."""
    tourist = db.scalar(select(User).where(User.email == "tourist@ghumna.test"))
    accommodation = db.scalar(
        select(Accommodation).where(Accommodation.status == "approved")
    )
    return tourist, accommodation


def test_seed_geography_is_idempotent(db_session: Session):
    seed_geography(db_session)
    first_provinces = db_session.scalar(select(func.count()).select_from(Province))
    first_districts = db_session.scalar(select(func.count()).select_from(District))

    seed_geography(db_session)
    second_provinces = db_session.scalar(select(func.count()).select_from(Province))
    second_districts = db_session.scalar(select(func.count()).select_from(District))

    assert first_provinces == 7
    assert second_provinces == first_provinces
    assert first_districts == 14
    assert second_districts == first_districts


def test_review_rating_must_be_between_1_and_5(db_session: Session):
    tourist, accommodation = get_review_target(db_session)
    review = Review(
        tourist_id=tourist.id,
        provider_id=accommodation.provider_id,
        accommodation_id=accommodation.id,
        rating=6,
        comment="Rating out of range",
    )
    db_session.add(review)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_review_must_point_to_exactly_one_listing(db_session: Session):
    tourist, accommodation = get_review_target(db_session)

    # No listing link at all.
    db_session.add(
        Review(tourist_id=tourist.id, provider_id=accommodation.provider_id, rating=4)
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Two listing links at the same time.
    db_session.add(
        Review(
            tourist_id=tourist.id,
            provider_id=accommodation.provider_id,
            accommodation_id=accommodation.id,
            tourism_service_id=1,
            rating=4,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_duplicate_review_by_same_tourist_is_blocked(db_session: Session):
    tourist, accommodation = get_review_target(db_session)

    db_session.add(
        Review(
            tourist_id=tourist.id,
            provider_id=accommodation.provider_id,
            accommodation_id=accommodation.id,
            rating=5,
            comment="First review",
        )
    )
    db_session.flush()

    db_session.add(
        Review(
            tourist_id=tourist.id,
            provider_id=accommodation.provider_id,
            accommodation_id=accommodation.id,
            rating=4,
            comment="Second review",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
