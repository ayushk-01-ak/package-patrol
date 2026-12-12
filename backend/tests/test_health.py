from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def test_health_returns_json():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert "api" in body
    assert "persistence" in body
    assert "sandbox" in body


def test_backend_no_longer_serves_the_removed_testing_frontend():
    response = client.get("/testing/")
    assert response.status_code == 404
