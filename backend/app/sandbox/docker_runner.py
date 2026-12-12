import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from typing import Iterable

from backend.app.config import get_settings
from backend.app.schemas import ExecutionRequest, ExecutionResult, ExecutionStatus


ALLOWED_IMAGES = {"python:3.12-slim", "alpine:3.20"}
ALLOWED_COMMAND_PREFIXES = {
    "python": {"python", "python3"},
    "node": {"node", "npm"},
    "sh": {"sh"},
}


class DockerSandboxUnavailable(RuntimeError):
    pass


class DockerSandboxRunner:
    def __init__(self) -> None:
        self.settings = get_settings()

    def runtime_status(self) -> dict:
        if shutil.which("docker") is None:
            return {"available": False, "mode": "docker", "reason": "Docker CLI unavailable"}
        try:
            result = subprocess.run(
                ["docker", "info", "--format", "{{json .ServerVersion}}"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return {"available": False, "mode": "docker", "reason": "Docker daemon check timed out"}
        if result.returncode != 0:
            return {
                "available": False,
                "mode": "docker",
                "reason": "Docker daemon unavailable",
            }
        return {"available": True, "mode": "docker", "reason": None}

    def _validate_command(self, command: Iterable[str]) -> list[str]:
        values = list(command)
        if not values:
            raise ValueError("Command must not be empty")
        first = values[0]
        allowed = set().union(*ALLOWED_COMMAND_PREFIXES.values())
        if first not in allowed:
            raise ValueError(f"Command not allowlisted: {first}")
        return values

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        status = self.runtime_status()
        started = datetime.now(timezone.utc)
        execution_id = f"exec_{uuid.uuid4().hex}"
        if not status["available"]:
            completed = datetime.now(timezone.utc)
            return ExecutionResult(
                execution_id=execution_id,
                status=ExecutionStatus.SANDBOX_UNAVAILABLE,
                stderr="SANDBOX_UNAVAILABLE: Docker daemon unavailable; host execution was not attempted.",
                duration_ms=int((completed - started).total_seconds() * 1000),
                timed_out=False,
                sandbox_metadata={"mode": "docker", "available": False},
                started_at=started,
                completed_at=completed,
            )
        if request.image not in ALLOWED_IMAGES:
            raise ValueError("Container image is not allowlisted")
        command = self._validate_command(request.command)
        args = [
            "docker", "run", "--rm",
            "--network", "none",
            "--read-only",
            "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=64m",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--cpus", str(self.settings.cpu_limit),
            "--memory", f"{self.settings.memory_limit_mb}m",
            "--pids-limit", str(self.settings.pids_limit),
            "--user", "65534:65534",
            "--workdir", request.working_directory,
        ]
        for key, value in sorted(request.environment.items()):
            if not key.isidentifier() or "\n" in value or "\r" in value:
                raise ValueError("Invalid environment variable")
            args.extend(["--env", f"{key}={value}"])
        args.extend([request.image, *command])

        timed_out = False
        try:
            result = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=self.settings.execution_timeout_seconds,
                check=False,
            )
            stdout = result.stdout[: self.settings.max_output_chars]
            stderr = result.stderr[: self.settings.max_output_chars]
            exit_code = result.returncode
        except subprocess.TimeoutExpired as error:
            timed_out = True
            stdout = (error.stdout or "")[: self.settings.max_output_chars]
            stderr = (error.stderr or "")[: self.settings.max_output_chars]
            exit_code = None
        completed = datetime.now(timezone.utc)
        duration_ms = int((completed - started).total_seconds() * 1000)
        status_value = ExecutionStatus.TIMED_OUT if timed_out else (
            ExecutionStatus.SUCCESS if exit_code == 0 else ExecutionStatus.FAILED
        )
        return ExecutionResult(
            execution_id=execution_id,
            status=status_value,
            exit_code=exit_code,
            stdout=stdout,
            stderr=stderr,
            duration_ms=duration_ms,
            timed_out=timed_out,
            resource_usage={
                "cpu_limit": self.settings.cpu_limit,
                "memory_limit_mb": self.settings.memory_limit_mb,
                "pids_limit": self.settings.pids_limit,
            },
            sandbox_metadata={"mode": "docker", "available": True, "network": "none"},
            started_at=started,
            completed_at=completed,
        )
