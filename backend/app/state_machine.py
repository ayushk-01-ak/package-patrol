from backend.app.schemas import RunState


TRANSITIONS = {
    RunState.CREATED: {RunState.TRIAGING, RunState.FAILED},
    RunState.TRIAGING: {RunState.TRIAGED, RunState.ESCALATED, RunState.FAILED},
    RunState.TRIAGED: {RunState.DETONATING, RunState.ESCALATED, RunState.FAILED},
    RunState.DETONATING: {
        RunState.DETONATION_PASSED,
        RunState.QUARANTINED,
        RunState.ESCALATED,
        RunState.FAILED,
    },
    RunState.DETONATION_PASSED: {RunState.BISECTING, RunState.ESCALATED, RunState.FAILED},
    RunState.BISECTING: {RunState.BENCHMARKING, RunState.ESCALATED, RunState.FAILED, RunState.QUARANTINED},
    RunState.BENCHMARKING: {RunState.AWAITING_APPROVAL, RunState.ESCALATED, RunState.COMPLETED, RunState.FAILED},
    RunState.AWAITING_APPROVAL: {RunState.APPROVED, RunState.REJECTED, RunState.ESCALATED},
    RunState.APPROVED: {RunState.COMPLETED, RunState.FAILED},
    RunState.REJECTED: {RunState.COMPLETED},
    RunState.ESCALATED: set(),
    RunState.QUARANTINED: set(),
    RunState.COMPLETED: set(),
    RunState.FAILED: set(),
}


def validate_transition(current: RunState, target: RunState) -> None:
    if target not in TRANSITIONS.get(current, set()):
        raise ValueError(f"Invalid run transition: {current.value} -> {target.value}")
