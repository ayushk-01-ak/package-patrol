import pytest

from backend.app.schemas import RunState
from backend.app.state_machine import validate_transition


def test_valid_transition():
    validate_transition(RunState.CREATED, RunState.TRIAGING)


def test_invalid_transition_is_rejected():
    with pytest.raises(ValueError):
        validate_transition(RunState.COMPLETED, RunState.TRIAGING)
