from fastapi import APIRouter, HTTPException

from backend.app.dependencies import database
from backend.app.services.official_registry import (
    OfficialRegistryError,
    get_package_metadata,
    get_version_artefacts,
)

router = APIRouter(prefix="/api/v1/mcp", tags=["mcp"])

SYNTHETIC_PACKAGE_FIXTURES = {
    "demo-http": ["1.0.0", "1.1.0", "1.2.0", "1.3.0", "2.0.0"],
    "demo-parser": ["1.0.0", "1.5.0", "2.0.0", "2.1.0"],
}


@router.get("/official-registry/{package_name}")
def official_registry_metadata(package_name: str):
    try:
        return get_package_metadata(package_name)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except OfficialRegistryError as error:
        raise HTTPException(status_code=502, detail=str(error))


@router.get("/official-registry/{package_name}/{version}")
def official_registry_artefacts(package_name: str, version: str):
    try:
        return get_version_artefacts(package_name, version)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except OfficialRegistryError as error:
        raise HTTPException(status_code=502, detail=str(error))


def record_invocation(server: str, tool: str, arguments: dict, result: dict) -> None:
    from backend.app.services.workflow import utcnow
    database.execute(
        "INSERT INTO tool_invocations(server_name,tool_name,arguments,result,created_at) VALUES(?,?,?,?,?)",
        (server, tool, database.dumps(arguments), database.dumps(result), utcnow()),
    )


@router.get("/registry/tools")
def registry_tools():
    return {
        "mode": "SIMULATED",
        "tools": [
            "search_package",
            "get_package_metadata",
            "list_versions",
            "get_dependencies",
        ],
    }


@router.post("/registry/{tool_name}")
def call_registry(tool_name: str, arguments: dict):
    package = arguments.get("package_name", "")
    if not isinstance(package, str) or not package.strip():
        raise HTTPException(status_code=400, detail="package_name is required")
    if tool_name == "search_package":
        result = {"mode": "SIMULATED", "packages": [name for name in SYNTHETIC_PACKAGE_FIXTURES if name.startswith(package)]}
    elif tool_name == "get_package_metadata":
        result = {
            "mode": "SIMULATED",
            "package_name": package,
            "source": "synthetic fixture",
            "versions": SYNTHETIC_PACKAGE_FIXTURES.get(package, []),
            "dependencies": {"demo-core": ">=1.0"},
        }
    elif tool_name == "list_versions":
        result = {"mode": "SIMULATED", "package_name": package, "versions": SYNTHETIC_PACKAGE_FIXTURES.get(package, [])}
    elif tool_name == "get_dependencies":
        result = {"mode": "SIMULATED", "package_name": package, "dependencies": {"demo-core": ">=1.0"}}
    else:
        raise HTTPException(status_code=404, detail="Unknown registry tool")
    record_invocation("package_registry", tool_name, arguments, result)
    return result


@router.get("/github/tools")
def github_tools():
    return {
        "mode": "SIMULATED",
        "tools": [
            "read_repository_metadata",
            "inspect_manifest",
            "prepare_change",
            "prepare_branch",
            "prepare_pull_request",
        ],
    }


@router.post("/github/{tool_name}")
def call_github(tool_name: str, arguments: dict):
    allowed = {
        "read_repository_metadata",
        "inspect_manifest",
        "prepare_change",
        "prepare_branch",
        "prepare_pull_request",
    }
    if tool_name not in allowed:
        raise HTTPException(status_code=404, detail="Unknown GitHub tool")
    run_id = arguments.get("run_id")
    if tool_name in {"prepare_change", "prepare_branch", "prepare_pull_request"}:
        if not isinstance(run_id, str) or not run_id:
            raise HTTPException(status_code=400, detail="run_id is required")
        approval = database.fetch_one(
            "SELECT * FROM approvals WHERE run_id=?",
            (run_id,),
        )
        if not approval or approval["status"] != "approved":
            raise HTTPException(status_code=409, detail="Approved run action required")
        required_action = "pr" if tool_name == "prepare_pull_request" else approval["proposed_action"]
        if required_action != approval["proposed_action"]:
            raise HTTPException(status_code=409, detail="Approval scope mismatch")
        if tool_name == "prepare_change":
            proposed_action = arguments.get("proposed_action")
            if proposed_action != approval["proposed_action"]:
                raise HTTPException(status_code=409, detail="Approval scope mismatch")
    result = {
        "mode": "SIMULATED",
        "tool": tool_name,
        "operations": [],
        "real_external_operation": False,
        "approved": True,
    }
    if tool_name == "prepare_pull_request":
        result["approval_required"] = True
    record_invocation("github", tool_name, arguments, result)
    return result
