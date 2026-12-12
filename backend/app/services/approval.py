from datetime import datetime, timezone
from backend.app.dependencies import database
from backend.app.services.workflow import add_event, get_run, transition_run
from backend.app.schemas import RunState


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_approval(run_id: str, proposed_action: str, reason: str,
                    evidence: dict, risk_level: str) -> dict:
    run = get_run(run_id)
    if not run:
        raise KeyError("Run not found")
    if not proposed_action in {"revert", "remove", "pin", "pr"}:
        raise ValueError("Unapproved action enum; patch/swap/PR require shared contract review")
    existing = get_approval(run_id)
    if existing:
        if existing["status"] == "pending":
            raise ValueError("Approval request already pending")
        raise ValueError("Approval decision already recorded")
    database.execute(
        """INSERT INTO approvals(run_id,proposed_action,reason,evidence,risk_level,status,
        decision,decision_maker,decided_at) VALUES(?,?,?,?,?,?,?,?,?)
        ON CONFLICT(run_id) DO UPDATE SET proposed_action=excluded.proposed_action,
        reason=excluded.reason,evidence=excluded.evidence,risk_level=excluded.risk_level""",
        (run_id, proposed_action, reason, database.dumps(evidence), risk_level,
         "pending", None, None, None),
    )
    transition_run(run_id, RunState.AWAITING_APPROVAL)
    add_event(run_id, "approval.requested", {
        "proposed_action": proposed_action,
        "risk_level": risk_level,
    })
    return get_approval(run_id)


def get_approval(run_id: str) -> dict | None:
    row = database.fetch_one("SELECT * FROM approvals WHERE run_id=?", (run_id,))
    if row:
        row["evidence"] = database.loads(row["evidence"])
    return row


def decide(run_id: str, decision: str, decision_maker: str | None) -> dict:
    approval = get_approval(run_id)
    if not approval:
        raise KeyError("Approval not found")
    if approval["status"] != "pending":
        raise ValueError("Approval decision already recorded")
    status = "approved" if decision == "approve" else "rejected"
    database.execute(
        "UPDATE approvals SET status=?,decision=?,decision_maker=?,decided_at=? WHERE run_id=?",
        (status, decision, decision_maker, utcnow(), run_id),
    )
    target = RunState.APPROVED if decision == "approve" else RunState.REJECTED
    transition_run(run_id, target)
    add_event(run_id, "approval.decided", {
        "decision": decision,
        "decision_maker": decision_maker,
    })
    return get_approval(run_id)
