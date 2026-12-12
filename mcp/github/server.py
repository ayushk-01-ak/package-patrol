from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mcp.server.fastmcp import FastMCP
from backend.app.dependencies import database


mcp = FastMCP("Package Patrol Mock GitHub")


@mcp.tool()
def read_repository_metadata() -> dict:
    """Read supplied mock repository metadata."""
    return {"mode": "SIMULATED", "repository": "mock/package-patrol", "live": False}


@mcp.tool()
def prepare_change(run_id: str, proposed_action: str) -> dict:
    """Prepare, but do not apply, a repository change."""
    if proposed_action not in {"revert", "remove", "pin", "pr"}:
        raise ValueError("Unsupported proposed action")
    approval = database.fetch_one(
        "SELECT * FROM approvals WHERE run_id=?",
        (run_id,),
    )
    if not approval or approval["status"] != "approved":
        raise PermissionError("Approved run action required")
    if approval["proposed_action"] != proposed_action:
        raise PermissionError("Approval scope mismatch")
    return {
        "mode": "SIMULATED",
        "run_id": run_id,
        "proposed_action": proposed_action,
        "applied": False,
        "approval_required": True,
    }


@mcp.tool()
def prepare_pull_request(run_id: str) -> dict:
    """Prepare a pull request without creating it externally."""
    approval = database.fetch_one(
        "SELECT * FROM approvals WHERE run_id=?",
        (run_id,),
    )
    if not approval or approval["status"] != "approved":
        raise PermissionError("Approved run action required")
    if approval["proposed_action"] != "pr":
        raise PermissionError("Approval scope mismatch")
    return {
        "mode": "SIMULATED",
        "run_id": run_id,
        "created": False,
        "approval_required": True,
    }


@mcp.tool()
def inspect_manifest(run_id: str, manifest: str) -> dict:
    """Inspect only a supplied manifest without modifying it."""
    return {
        "mode": "SIMULATED",
        "run_id": run_id,
        "manifest": manifest,
        "changes": [],
        "approval_required": True,
    }


@mcp.tool()
def prepare_branch(run_id: str, branch_name: str) -> dict:
    """Prepare a branch description without contacting GitHub."""
    return {
        "mode": "SIMULATED",
        "run_id": run_id,
        "branch_name": branch_name,
        "created": False,
        "approval_required": True,
    }


if __name__ == "__main__":
    mcp.run()
