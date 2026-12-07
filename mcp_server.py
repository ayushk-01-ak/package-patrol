"""Package Patrol MCP Server for TrueForge (Streamable HTTP on localhost:8000/mcp)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import shutil
import tempfile
from typing import Any

from fastmcp import FastMCP

from core.github_and_sandbox import GitHubClient, RepoSandbox
from core.patrol_tools import (
    PatrolMemory,
    apply_requirement_change,
    binary_search_versions,
    compact_build_log,
    fetch_pypi_versions,
    load_policy,
    scan_repository,
)

mcp = FastMCP("PackagePatrol")
_MEMORY = PatrolMemory("data/memory.json")


def _is_remote(target: str) -> bool:
    t = target.strip()
    return t.startswith(("http://", "https://", "git@")) or ("/" in t and not Path(t).exists())


@mcp.tool
def scan_github_repo(repo_url: str, branch: str = "main", run_tests: bool = False) -> dict[str, Any]:
    """Clone any public/private GitHub repo (or local folder) and run a full 8-point audit."""
    temp_dir = Path(tempfile.mkdtemp(prefix="patrol_scan_")) if _is_remote(repo_url) else None
    try:
        repo_dir = GitHubClient().clone(repo_url, temp_dir / "repo", branch=branch) if temp_dir else Path(repo_url).resolve()
        report = scan_repository(repo_dir, check_live_apis=True)

        for issue in report["issues"]:
            if issue["category"] in ("typosquatting_risk", "nonexistent_package"):
                _MEMORY.record_quarantine(issue["package"], "any", issue["detail"])

        if run_tests:
            policy = load_policy()
            with RepoSandbox(repo_dir, isolated_venv=False) as sb:
                report["test_run"] = sb.run_tests(policy["test_command"])
        return report
    finally:
        if temp_dir and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


@mcp.tool
def compact_log_and_check_memory(raw_log: str, package_name: str = "") -> dict[str, Any]:
    """Compact noisy CI/pytest logs to save LLM context and check Memory for known fixes."""
    compacted = compact_build_log(raw_log)
    known_fix = _MEMORY.lookup_fix(package_name, compacted["error_signature"]) if package_name else None
    return {**compacted, "known_fix_from_memory": known_fix}


@mcp.tool
def detonate_package(package_name: str, package_version: str = "any", local_module_dir: str = "") -> dict[str, Any]:
    """Test a package in an isolated sandbox with .env.canary bait and Python audit hooks."""
    if prior := _MEMORY.check_quarantine(package_name, package_version):
        return {"package": package_name, "verdict": "quarantine", "blocked_by_memory": True, "reason": prior["reason"]}

    extra = Path(local_module_dir).resolve() if local_module_dir else None
    with RepoSandbox(extra or Path("."), isolated_venv=False) as sb:
        result = sb.detonate(package_name, extra_path=extra)

    if result["verdict"] == "quarantine":
        _MEMORY.record_quarantine(package_name, package_version, f"Canary/network access: {result}")
    return {**result, "blocked_by_memory": False}


@mcp.tool
def bisect_package_versions(
    repo_url: str,
    package_name: str,
    branch: str = "main",
    versions: list[str] | None = None,
) -> dict[str, Any]:
    """Run real O(log N) binary search across PyPI versions inside an isolated sandbox."""
    if prior := _MEMORY.check_quarantine(package_name):
        return {"blocked_by_memory": True, "verdict": "quarantine", "reason": prior["reason"]}

    policy = load_policy()
    version_list = versions or fetch_pypi_versions(package_name, limit=12)
    if not version_list:
        return {"error": f"No PyPI versions found for {package_name}."}

    temp_dir = Path(tempfile.mkdtemp(prefix="patrol_bisect_")) if _is_remote(repo_url) else None
    try:
        repo_dir = GitHubClient().clone(repo_url, temp_dir / "repo", branch=branch) if temp_dir else Path(repo_url).resolve()
        with RepoSandbox(repo_dir, isolated_venv=True) as sb:
            sb.install(["pytest"])
            if (sb.work_dir / "requirements.txt").exists():
                sb.install(["-r", "requirements.txt"])

            def _test_version(ver: str) -> dict[str, Any]:
                inst = sb.install([f"{package_name}=={ver}"])
                if inst["exit_code"] != 0:
                    return {"passed": False, "exit_code": inst["exit_code"], "duration_ms": inst["install_ms"]}
                return sb.run_tests(policy["test_command"])

            return binary_search_versions(version_list, _test_version)
    finally:
        if temp_dir and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


@mcp.tool
def check_patrol_memory(package_name: str, package_version: str = "", error_signature: str = "") -> dict[str, Any]:
    """Query persistent memory for prior quarantines or verified past fixes."""
    return {
        "quarantine_record": _MEMORY.check_quarantine(package_name, package_version),
        "known_fix": _MEMORY.lookup_fix(package_name, error_signature) if error_signature else None,
    }


@mcp.tool
def apply_fix_and_open_pr(
    repo_url: str,
    action: str,
    package_name: str,
    version: str = "",
    branch: str = "main",
    error_signature: str = "verified_fix",
    summary: str = "",
) -> dict[str, Any]:
    """[REQUIRES HUMAN APPROVAL IN TRUEFORGE] Apply a verified fix and open a real GitHub PR."""
    policy = load_policy()
    if action not in policy["allow_actions"]:
        return {"status": "blocked_by_policy", "reason": f"Action '{action}' is not in config.yaml allow_actions."}

    temp_dir = Path(tempfile.mkdtemp(prefix="patrol_pr_")) if _is_remote(repo_url) else None
    try:
        gh = GitHubClient()
        repo_dir = gh.clone(repo_url, temp_dir / "repo", branch=branch) if temp_dir else Path(repo_url).resolve()
        apply_requirement_change(repo_dir, action, package_name, version)
        post_scan = scan_repository(repo_dir, check_live_apis=False)

        _MEMORY.record_fix(package_name, error_signature, action, version)

        if temp_dir:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            fix_branch = f"package-patrol/{action}-{package_name}-{stamp}"
            title = f"fix(deps): {action} {package_name}" + (f"=={version}" if version else "")
            body = (
                f"### Package Patrol Verified Fix\n"
                f"- **Action:** `{action}` `{package_name}` {version}\n"
                f"- **New Health Score:** `{post_scan['health_score']}/100` (Grade {post_scan['grade']})\n"
                f"- **Summary:** {summary or 'Verified in isolated sandbox and approved via TrueForge.'}\n"
            )
            pr = gh.push_and_open_pr(repo_dir, repo_url, fix_branch, branch, title, body)
            return {"status": "pr_opened", "pr": pr, "new_health_score": post_scan["health_score"]}

        return {"status": "applied_locally", "file": str(repo_dir / "requirements.txt"), "new_health_score": post_scan["health_score"]}
    finally:
        if temp_dir and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", port=8000)