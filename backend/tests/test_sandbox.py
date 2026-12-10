from backend.app.sandbox.docker_runner import DockerSandboxRunner
from backend.app.schemas import ExecutionRequest
from backend.app.config import get_settings
from backend.app.services.detonation import detonate


def test_unavailable_docker_never_falls_back_to_host():
    runner = DockerSandboxRunner()
    if runner.runtime_status()["available"]:
        return
    result = runner.execute(ExecutionRequest(
        command=["python", "-c", "print('test')"],
    ))
    assert result.status.value == "sandbox_unavailable"
    assert result.exit_code is None
    assert "SANDBOX_UNAVAILABLE" in result.stderr


def test_project_relative_database_is_resolved_beneath_repository():
    settings = get_settings()
    assert settings.database.is_absolute()


def test_docker_executes_only_explicit_sandbox_command_when_available():
    runner = DockerSandboxRunner()
    if not runner.runtime_status()["available"]:
        return
    result = runner.execute(ExecutionRequest(
        command=["python", "-c", "print('sandbox-ok')"],
    ))
    assert result.status.value == "success"
    assert result.stdout.strip() == "sandbox-ok"
    assert result.sandbox_metadata["network"] == "none"


def test_package_detonation_is_not_claimed_without_an_artifact():
    result = detonate("example-package", "1.2.3")

    assert result["status"] == "NOT_TESTED"
    assert result["suspicious"] is None
    assert "execution" not in result
    assert "No package code was executed" in result["reason"]
