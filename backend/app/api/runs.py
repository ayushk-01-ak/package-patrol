from fastapi import APIRouter, HTTPException, Query

from backend.app.dependencies import database
from backend.app.schemas import CreateRunRequest, RunReport
from backend.app.services.workflow import (
    create_run,
    get_attempts,
    get_run,
    transition_run,
)
from backend.app.services.detonation import detonate
from backend.app.services.bisect import bisect
from backend.app.schemas import RunState

router = APIRouter(prefix="/api/v1/runs", tags=["runs"])


def _project_benchmark_rows(run_id: str) -> list[dict]:
    rows = database.fetch_all(
        "SELECT measurements FROM benchmarks WHERE run_id=? ORDER BY id",
        (run_id,),
    )
    project_rows = []
    for row in rows:
        measurements = database.loads(row["measurements"])
        if (
            isinstance(measurements, dict)
            and measurements.get("measurement_source") == "project_test_suite"
        ):
            project_rows.append(measurements)
    return project_rows


@router.get("")
def list_runs(limit: int = Query(default=20, ge=1, le=100)):
    return database.fetch_all(
        "SELECT * FROM runs ORDER BY created_at DESC LIMIT ?",
        (limit,),
    )


@router.post("", status_code=201)
def start_run(request: CreateRunRequest):
    run = create_run(
        request.package_name,
        request.failing_version,
        request.original_version,
        request.project_snapshot,
    )
    run_id = run["run_id"]
    try:
        transition_run(run_id, RunState.TRIAGING)
        transition_run(run_id, RunState.TRIAGED)
        transition_run(run_id, RunState.DETONATING)
        detonation = detonate(request.package_name, request.failing_version)
        if detonation["suspicious"] is True:
            transition_run(run_id, RunState.QUARANTINED, {
                "detonation": detonation,
            })
        elif detonation["status"] == "SANDBOX_UNAVAILABLE":
            transition_run(run_id, RunState.FAILED, {
                "reason": "SANDBOX_UNAVAILABLE",
                "detonation": detonation,
            })
        elif detonation["status"] == "NOT_TESTED":
            bisect_result = bisect(run_id, request.package_name, request.failing_version)
            transition_run(run_id, RunState.ESCALATED, {
                "stop_reason": "project_source_and_tests_required",
                "exact_question": (
                    "Provide the project source and failing test command before candidate versions are tested."
                ),
                "detonation": detonation,
                "bisect": bisect_result,
            })
            run = get_run(run_id)
            run["detonation"] = detonation
            run["bisect"] = bisect_result
            return run
        else:
            transition_run(run_id, RunState.DETONATION_PASSED)
            transition_run(run_id, RunState.BISECTING)
            bisect_result = bisect(run_id, request.package_name, request.failing_version)
            transition_run(run_id, RunState.ESCALATED, {
                "stop_reason": "project_tests_required",
                "bisect": bisect_result,
            })
            run = get_run(run_id)
            run["detonation"] = detonation
            run["bisect"] = bisect_result
            return run
        run = get_run(run_id)
        run["detonation"] = detonation
        return run
    except (ValueError, KeyError) as error:
        raise HTTPException(status_code=409, detail=str(error))


@router.get("/{run_id}")
def read_run(run_id: str):
    run = get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    rows = database.fetch_all(
        "SELECT event_type,payload FROM events WHERE run_id=? ORDER BY id",
        (run_id,),
    )
    for row in rows:
        payload = database.loads(row["payload"])
        if "detonation" in payload:
            run["detonation"] = payload["detonation"]
        if "bisect" in payload:
            run["bisect"] = payload["bisect"]
    benchmark_rows = _project_benchmark_rows(run_id)
    if benchmark_rows:
        run["benchmark"] = benchmark_rows[-1]
    return run


@router.get("/{run_id}/events")
def read_events(run_id: str):
    if not get_run(run_id):
        raise HTTPException(status_code=404, detail="Run not found")
    rows = database.fetch_all(
        "SELECT * FROM events WHERE run_id=? ORDER BY id",
        (run_id,),
    )
    for row in rows:
        row["payload"] = database.loads(row["payload"])
    return rows


@router.get("/{run_id}/report")
def read_report(run_id: str):
    run = get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    attempts = get_attempts(run_id)
    verified_attempts = [
        attempt for attempt in attempts
        if attempt["evidence"].get("project_test") is True
    ]
    winner = next(
        (attempt["candidate_version"] for attempt in verified_attempts if attempt["status"] == "PASS"),
        None,
    )
    next_action = {
        "AWAITING_APPROVAL": "human approval required",
        "ESCALATED": "human intervention required",
        "QUARANTINED": "do not execute package",
        "COMPLETED": "no further action",
    }.get(run["state"], "inspect run evidence")
    benchmark_rows = _project_benchmark_rows(run_id)
    return RunReport(
        run_id=run_id,
        state=RunState(run["state"]),
        error_class="dependency compatibility" if verified_attempts else None,
        attempts=attempts,
        winner=winner,
        benchmark_rows=benchmark_rows,
        next_action=next_action,
    )


@router.get("/{run_id}/handoff")
def read_handoff(run_id: str):
    run = get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    if run["state"] not in {"ESCALATED", "QUARANTINED"}:
        raise HTTPException(status_code=409, detail="Run has not reached handoff")
    attempts = get_attempts(run_id)
    event_type = "run.quarantined" if run["state"] == "QUARANTINED" else "run.escalated"
    state_event = database.fetch_one(
        "SELECT payload FROM events WHERE run_id=? AND event_type=? ORDER BY id DESC LIMIT 1",
        (run_id, event_type),
    )
    escalation = database.loads(state_event["payload"]) if state_event else {}
    default_question = (
        "Package execution was quarantined by security policy. Should this dependency be removed or replaced?"
        if run["state"] == "QUARANTINED"
        else "Which dependency version or code change should be applied after Package Patrol stopped?"
    )
    default_stop_reason = (
        "security_quarantine"
        if run["state"] == "QUARANTINED"
        else "attempt_budget_or_repeated_error"
    )
    return {
        "run_id": run_id,
        "what_was_attempted": [
            f"{attempt['candidate_version']} -> {attempt['status']}"
            for attempt in attempts
        ],
        "key_log_lines": [
            line
            for attempt in attempts
            for line in attempt["log_lines"]
        ],
        "exact_question": escalation.get("exact_question", default_question),
        "stop_reason": escalation.get("stop_reason", default_stop_reason),
        "attempts": attempts,
    }
