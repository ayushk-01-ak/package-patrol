import hashlib
from datetime import datetime, timezone
from uuid import uuid4

from backend.app.dependencies import database
from backend.app.schemas import RunState
from backend.app.state_machine import validate_transition
from backend.app.config import get_settings


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def add_event(run_id: str, event_type: str, payload: dict) -> None:
    database.execute(
        "INSERT INTO events(run_id,event_type,payload,created_at) VALUES(?,?,?,?)",
        (run_id, event_type, database.dumps(payload), utcnow()),
    )


def create_run(package_name: str, failing_version: str, original_version: str | None, project_snapshot: str) -> dict:
    run_id = f"run_{uuid4().hex}"
    now = utcnow()
    database.execute(
        """INSERT INTO runs(run_id,state,package_name,failing_version,original_version,
        project_snapshot,attempt_count,error_signature,repeated_error_count,created_at,updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (run_id, RunState.CREATED.value, package_name, failing_version, original_version,
         project_snapshot, 0, None, 0, now, now),
    )
    add_event(run_id, "run.created", {"package_name": package_name, "failing_version": failing_version})
    return get_run(run_id)


def get_run(run_id: str) -> dict | None:
    row = database.fetch_one("SELECT * FROM runs WHERE run_id=?", (run_id,))
    return row


def transition_run(run_id: str, target: RunState, event_payload: dict | None = None) -> dict:
    row = get_run(run_id)
    if not row:
        raise KeyError("Run not found")
    current = RunState(row["state"])
    validate_transition(current, target)
    database.execute(
        "UPDATE runs SET state=?,updated_at=? WHERE run_id=?",
        (target.value, utcnow(), run_id),
    )
    add_event(run_id, f"run.{target.value.lower()}", event_payload or {})
    return get_run(run_id)


def classify_error(stderr: str) -> str:
    text = (stderr or "").lower()
    if "module" in text or "cannot find" in text:
        return "visibility/module error"
    if "conflict" in text or "requires" in text:
        return "transitive dependency conflict"
    if "export" in text or "attribute" in text or "api" in text:
        return "API rename"
    if text:
        return "version drift"
    return "unknown"


def error_signature(stderr: str) -> str:
    normalized = " ".join((stderr or "unknown").lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def record_attempt(run_id: str, candidate_version: str, status: str, stderr: str = "",
                   evidence: dict | None = None, duration_ms: int | None = None) -> dict:
    settings = get_settings()
    row = get_run(run_id)
    if not row:
        raise KeyError("Run not found")
    failed = status != "PASS"
    signature = error_signature(stderr) if failed else None
    database.execute(
        """INSERT INTO attempts(run_id,candidate_version,status,error_signature,log_lines,evidence,duration_ms,created_at)
        VALUES(?,?,?,?,?,?,?,?)""",
        (run_id, candidate_version, status, signature,
         database.dumps([line for line in stderr.splitlines()[-20:] if line]),
         database.dumps(evidence or {}), duration_ms, utcnow()),
    )
    attempt_count = int(row["attempt_count"]) + 1
    repeated = int(row["repeated_error_count"])
    if signature:
        repeated = repeated + 1 if signature == row["error_signature"] else 1
    latest_signature = signature or row["error_signature"]
    failed_attempt_count = database.fetch_one(
        "SELECT COUNT(*) AS count FROM attempts WHERE run_id=? AND status!='PASS'",
        (run_id,),
    )["count"]
    database.execute(
        """UPDATE runs SET attempt_count=?,error_signature=?,repeated_error_count=?,updated_at=? WHERE run_id=?""",
        (attempt_count, latest_signature, repeated, utcnow(), run_id),
    )
    add_event(run_id, "attempt.recorded", {
        "candidate_version": candidate_version,
        "status": status,
        "attempt_count": attempt_count,
        "failed_attempt_count": failed_attempt_count,
    })
    if failed_attempt_count >= settings.max_attempts:
        transition_run(run_id, RunState.ESCALATED, {
            "stop_reason": f"failed_attempt_budget_reached:{settings.max_attempts}",
        })
    elif repeated >= settings.repeated_error_threshold:
        transition_run(run_id, RunState.ESCALATED, {"stop_reason": "repeated_error_signature"})
    return get_run(run_id)


def get_attempts(run_id: str) -> list[dict]:
    rows = database.fetch_all(
        "SELECT * FROM attempts WHERE run_id=? ORDER BY id",
        (run_id,),
    )
    for row in rows:
        row["log_lines"] = database.loads(row["log_lines"])
        row["evidence"] = database.loads(row["evidence"])
    return rows
