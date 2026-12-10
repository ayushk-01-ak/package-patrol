from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def test_unverified_run_does_not_create_approval():
    response = client.post("/api/v1/runs", json={
        "package_name": "demo-http",
        "failing_version": "2.0.0",
        "original_version": "1.2.0",
    })
    assert response.status_code == 201
    assert response.json()["state"] == "ESCALATED"
    run_id = response.json()["run_id"]

    approval = client.get(f"/api/v1/runs/{run_id}/approval")
    report = client.get(f"/api/v1/runs/{run_id}/report")
    handoff = client.get(f"/api/v1/runs/{run_id}/handoff")

    assert approval.status_code == 404
    assert report.json()["attempts"] == []
    assert report.json()["winner"] is None
    assert handoff.status_code == 200
    assert handoff.json()["stop_reason"] == "project_source_and_tests_required"
