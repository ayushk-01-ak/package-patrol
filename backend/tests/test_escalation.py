from backend.app.persistence import Database
from backend.app.schemas import RunState
from backend.app.services import workflow


def setup_bisecting_run(tmp_path, monkeypatch):
    database = Database(tmp_path / "workflow.db")
    monkeypatch.setattr(workflow, "database", database)
    run = workflow.create_run("demo-http", "2.0.0", "1.2.0", "synthetic")
    workflow.transition_run(run["run_id"], RunState.TRIAGING)
    workflow.transition_run(run["run_id"], RunState.TRIAGED)
    workflow.transition_run(run["run_id"], RunState.DETONATING)
    workflow.transition_run(run["run_id"], RunState.DETONATION_PASSED)
    workflow.transition_run(run["run_id"], RunState.BISECTING)
    return run["run_id"]


def test_escalation_budget_counts_failed_attempts_only(tmp_path, monkeypatch):
    run_id = setup_bisecting_run(tmp_path, monkeypatch)

    workflow.record_attempt(run_id, "1.1.0", "PASS")
    workflow.record_attempt(run_id, "1.2.0", "PASS")
    run = workflow.record_attempt(run_id, "1.3.0", "TEST_FAILURE", "API mismatch")

    assert run["attempt_count"] == 3
    assert run["state"] == RunState.BISECTING.value


def test_repeated_error_signature_escalates_before_attempt_budget(tmp_path, monkeypatch):
    run_id = setup_bisecting_run(tmp_path, monkeypatch)

    workflow.record_attempt(run_id, "1.1.0", "INSTALL_FAILURE", "same install error")
    run = workflow.record_attempt(run_id, "1.2.0", "INSTALL_FAILURE", "same install error")

    assert run["attempt_count"] == 2
    assert run["repeated_error_count"] == 2
    assert run["state"] == RunState.ESCALATED.value
