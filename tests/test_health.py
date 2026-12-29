from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint_reports_connected_database():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"


def test_home_page_renders():
    response = client.get("/")

    assert response.status_code == 200
    assert "ghumna_jum" in response.text
