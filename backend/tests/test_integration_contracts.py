import io
import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.dependencies import database
from backend.app.main import app
from backend.app.services.official_registry import get_package_metadata


client = TestClient(app)


def test_synthetic_registry_tools_are_discoverable_and_labelled():
    tools = client.get("/api/v1/mcp/registry/tools")
    assert tools.status_code == 200
    assert tools.json()["mode"] == "SIMULATED"
    assert "get_package_metadata" in tools.json()["tools"]


def test_synthetic_registry_rejects_missing_package():
    response = client.post("/api/v1/mcp/registry/list_versions", json={"other": "x"})
    assert response.status_code == 400


def test_runs_list_returns_created_persisted_run():
    created = client.post(
        "/api/v1/runs",
        json={
            "package_name": "demo-http",
            "failing_version": "2.0.0",
            "original_version": "1.2.0",
        },
    )
    assert created.status_code == 201
    run_id = created.json()["run_id"]

    listed = client.get("/api/v1/runs?limit=20")

    assert listed.status_code == 200
    assert run_id in {run["run_id"] for run in listed.json()}


def test_run_without_project_tests_does_not_claim_candidate_winner():
    created = client.post(
        "/api/v1/runs",
        json={"package_name": "tensorflow", "failing_version": "2.22.0"},
    )
    run_id = created.json()["run_id"]

    report = client.get(f"/api/v1/runs/{run_id}/report")
    handoff = client.get(f"/api/v1/runs/{run_id}/handoff")
    detail = client.get(f"/api/v1/runs/{run_id}")

    assert created.json()["state"] == "ESCALATED"
    assert created.json()["bisect"]["status"] == "NOT_TESTED"
    assert created.json()["bisect"]["candidate_outcomes"] == []
    assert report.json()["winner"] is None
    assert report.json()["attempts"] == []
    assert handoff.json()["stop_reason"] == "project_source_and_tests_required"
    assert detail.json()["detonation"]["status"] == "NOT_TESTED"


def test_report_omits_synthetic_benchmarks():
    created = client.post(
        "/api/v1/runs",
        json={"package_name": "demo-package", "failing_version": "1.0.0"},
    )
    run_id = created.json()["run_id"]
    database.execute(
        "INSERT INTO benchmarks(run_id,candidate_version,measurements,created_at) VALUES(?,?,?,?)",
        (run_id, "1.0.0", database.dumps({"measurement_source": "synthetic", "duration_ms": 1}), "2024-01-01T00:00:00+00:00"),
    )
    database.execute(
        "INSERT INTO benchmarks(run_id,candidate_version,measurements,created_at) VALUES(?,?,?,?)",
        (run_id, "1.1.0", database.dumps({"measurement_source": "project_test_suite", "duration_ms": 20}), "2024-01-01T00:00:01+00:00"),
    )

    report = client.get(f"/api/v1/runs/{run_id}/report")
    detail = client.get(f"/api/v1/runs/{run_id}")

    assert report.json()["benchmark_rows"] == [
        {"duration_ms": 20, "measurement_source": "project_test_suite"}
    ]
    assert detail.json()["benchmark"] == {
        "duration_ms": 20,
        "measurement_source": "project_test_suite",
    }


def test_github_mock_change_requires_approval():
    response = client.post(
        "/api/v1/mcp/github/prepare_pull_request",
        json={"run_id": "run_not_approved"},
    )
    assert response.status_code == 409


def test_official_registry_adapter_uses_registry_document():
    document = {
        "info": {"name": "demo-real", "version": "1.2.3"},
        "releases": {"1.0.0": [], "1.2.3": [{}]},
    }

    class Response(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    with patch(
        "urllib.request.urlopen",
        return_value=Response(json.dumps(document).encode("utf-8")),
    ):
        result = get_package_metadata("demo-real")

    assert result["mode"] == "OFFICIAL"
    assert result["latest_version"] == "1.2.3"
