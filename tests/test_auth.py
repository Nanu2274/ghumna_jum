"""Tests for registration, login, logout and role checks."""

import uuid

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.dependencies.auth import require_role
from app.main import app
from app.models import User

PASSWORD = "Testpass1"


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def created_emails():
    """Track emails created by a test and delete those users afterwards."""
    emails: list[str] = []
    yield emails
    db = SessionLocal()
    try:
        for email in emails:
            user = db.scalar(select(User).where(User.email == email))
            if user is not None:
                db.delete(user)
        db.commit()
    finally:
        db.close()


def new_email(created_emails: list[str]) -> str:
    email = f"test.{uuid.uuid4().hex[:10]}@ghumna.test"
    created_emails.append(email)
    return email


def test_api_register_login_and_logout(client, created_emails):
    email = new_email(created_emails)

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
    body = response.json()
    assert body["email"] == email
    assert body["role"] == "tourist"
    assert "password" not in response.text
    assert "password_hash" not in response.text

    # Register starts a session straight away.
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == email

    # Logout clears the session.
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401

    # Login with a wrong password fails.
    wrong = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "Wrongpass1"}
    )
    assert wrong.status_code == 401

    # Login with the right password works.
    right = client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert right.status_code == 200
    assert right.json()["email"] == email
    assert client.get("/api/v1/auth/me").status_code == 200


def test_api_register_rejects_duplicate_email(client, created_emails):
    email = new_email(created_emails)
    payload = {
        "full_name": "First User",
        "email": email,
        "password": PASSWORD,
        "role": "tourist",
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    assert client.post("/api/v1/auth/register", json=payload).status_code == 409


def test_api_register_cannot_create_admin(client, created_emails):
    email = new_email(created_emails)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Fake Admin",
            "email": email,
            "password": PASSWORD,
            "role": "admin",
        },
    )
    assert response.status_code == 422


def test_api_register_rejects_weak_password(client, created_emails):
    email = new_email(created_emails)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Weak Password",
            "email": email,
            "password": "password",
            "role": "tourist",
        },
    )
    assert response.status_code == 422


def test_role_dependency_blocks_other_roles():
    dependency = require_role("admin")
    tourist = User(
        id=1, full_name="T", email="t@example.test", password_hash="x", role="tourist"
    )
    admin = User(
        id=2, full_name="A", email="a@example.test", password_hash="x", role="admin"
    )

    with pytest.raises(HTTPException) as error:
        dependency(current_user=tourist)
    assert error.value.status_code == 403

    assert dependency(current_user=admin) is admin


def test_register_page_creates_account_and_redirects(client, created_emails):
    email = new_email(created_emails)

    page = client.get("/register")
    assert page.status_code == 200
    assert "Create an account" in page.text

    response = client.post(
        "/register",
        data={
            "full_name": "Page User",
            "email": email,
            "password": PASSWORD,
            "role": "provider",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/"

    home = client.get("/")
    assert "Page User" in home.text
    assert "provider" in home.text


def test_register_page_shows_validation_error(client, created_emails):
    email = new_email(created_emails)
    response = client.post(
        "/register",
        data={
            "full_name": "Bad Password",
            "email": email,
            "password": "short",
            "role": "tourist",
        },
    )
    assert response.status_code == 400
    assert "8 characters" in response.text or "Password" in response.text


def test_login_page_and_logout(client, created_emails):
    email = new_email(created_emails)
    client.post(
        "/api/v1/auth/register",
        json={"full_name": "Login Page", "email": email, "password": PASSWORD},
    )
    client.post("/api/v1/auth/logout")

    login_page = client.get("/login")
    assert login_page.status_code == 200
    assert "Log in" in login_page.text

    wrong = client.post(
        "/login",
        data={"email": email, "password": "Wrongpass1", "next_url": "/"},
    )
    assert wrong.status_code == 401
    assert "Invalid email or password." in wrong.text

    # An outside URL in next_url must not be used as a redirect target.
    good = client.post(
        "/login",
        data={
            "email": email,
            "password": PASSWORD,
            "next_url": "https://evil.example/phish",
        },
        follow_redirects=False,
    )
    assert good.status_code == 303
    assert good.headers["location"] == "/"

    logout = client.post("/logout", follow_redirects=False)
    assert logout.status_code == 303
    assert logout.headers["location"] == "/login"
    assert client.get("/api/v1/auth/me").status_code == 401
