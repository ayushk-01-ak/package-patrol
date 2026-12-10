from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class RunState(str, Enum):
    CREATED = "CREATED"
    TRIAGING = "TRIAGING"
    TRIAGED = "TRIAGED"
    DETONATING = "DETONATING"
    DETONATION_PASSED = "DETONATION_PASSED"
    QUARANTINED = "QUARANTINED"
    BISECTING = "BISECTING"
    BENCHMARKING = "BENCHMARKING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ESCALATED = "ESCALATED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ExecutionStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    SANDBOX_UNAVAILABLE = "sandbox_unavailable"


class ExecutionRequest(BaseModel):
    image: str = Field(default="python:3.12-slim", max_length=255)
    command: list[str] = Field(min_length=1, max_length=20)
    working_directory: str = Field(default="/tmp", max_length=255)
    environment: dict[str, str] = Field(default_factory=dict, max_length=32)
    package_name: str | None = Field(default=None, max_length=200)
    package_version: str | None = Field(default=None, max_length=100)


class ExecutionResult(BaseModel):
    execution_id: str
    status: ExecutionStatus
    exit_code: int | None = None
    stdout: str = ""
    stderr: str = ""
    duration_ms: int
    timed_out: bool = False
    resource_usage: dict[str, Any] = Field(default_factory=dict)
    sandbox_metadata: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime
    completed_at: datetime


class CreateRunRequest(BaseModel):
    package_name: str = Field(min_length=1, max_length=200)
    failing_version: str = Field(min_length=1, max_length=100)
    original_version: str | None = Field(default=None, max_length=100)
    project_snapshot: str = Field(default="not-provided", max_length=100)


class Event(BaseModel):
    id: int
    run_id: str
    event_type: str
    payload: dict[str, Any]
    created_at: datetime


class Run(BaseModel):
    run_id: str
    state: RunState
    package_name: str
    failing_version: str
    original_version: str | None
    project_snapshot: str
    attempt_count: int
    error_signature: str | None = None
    repeated_error_count: int = 0
    created_at: datetime
    updated_at: datetime


class Attempt(BaseModel):
    id: int
    run_id: str
    candidate_version: str
    status: str
    error_signature: str | None = None
    log_lines: list[str] = Field(default_factory=list)
    evidence: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int | None = None
    created_at: datetime


class ApprovalRequest(BaseModel):
    run_id: str
    proposed_action: str
    reason: str
    evidence: dict[str, Any]
    risk_level: str
    status: str = "pending"
    decision: str | None = None
    decision_maker: str | None = None
    decided_at: datetime | None = None


class ApprovalDecision(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    decision_maker: str | None = Field(default=None, max_length=200)


class HandoffReport(BaseModel):
    run_id: str
    what_was_attempted: list[str]
    key_log_lines: list[str]
    exact_question: str
    stop_reason: str
    attempts: list[Attempt]


class RunReport(BaseModel):
    run_id: str
    state: RunState
    error_class: str | None
    attempts: list[Attempt]
    winner: str | None
    benchmark_rows: list[dict[str, Any]]
    next_action: str
