from fastapi import APIRouter

from backend.app.dependencies import database
from backend.app.sandbox.docker_runner import DockerSandboxRunner

router = APIRouter(tags=["health"])


@router.get("/api/v1/health")
def health():
    sandbox = DockerSandboxRunner().runtime_status()
    try:
        with database.connect() as connection:
            connection.execute("SELECT 1").fetchone()
        persistence = {"available": True}
    except Exception:
        persistence = {"available": False}
    return {
        "status": "ok" if persistence["available"] else "degraded",
        "api": {"available": True},
        "persistence": persistence,
        "sandbox": sandbox,
        "mcp": {"registry": "available", "github": "available"},
        "agent_integration": {"status": "deterministic mock boundary"},
    }
