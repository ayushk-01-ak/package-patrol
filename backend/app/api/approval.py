from fastapi import APIRouter, HTTPException

from backend.app.schemas import ApprovalDecision
from backend.app.services.approval import create_approval, decide, get_approval

router = APIRouter(tags=["approval"])


@router.get("/api/v1/runs/{run_id}/approval")
def get_pending_approval(run_id: str):
    approval = get_approval(run_id)
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    return approval


@router.post("/api/v1/runs/{run_id}/approval")
def record_approval(run_id: str, decision: ApprovalDecision):
    try:
        return decide(run_id, decision.decision, decision.decision_maker)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))
