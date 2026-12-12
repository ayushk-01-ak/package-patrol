"""Package Patrol MCP Server for TrueForge (Streamable HTTP on 127.0.0.1:8010/mcp).

Exposes 7 focused tools across the 3-Sub-Agent workflow:
  [Security Officer]        scan_github_repo, detonate_package
  [Recovery & Migration]    compact_log_and_check_memory, bisect_package_versions,
                            auto_migrate_and_benchmark, record_failed_attempt
  [Release Gatekeeper]      apply_fix_and_open_pr (Compulsory TrueForge Tool Approval)
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import shutil
import tempfile
from typing import Any

from mcp.server.fastmcp import FastMCP

from core.github_and_sandbox import GitHubClient, RepoSandbox
from core.migration_and_benchmark import (
    apply_symbol_migration,
    build_executive_pr_body,
    score_benchmark_candidates,
)
from core.patrol_tools import (
    CircuitBreaker,
    PatrolMemory,
    apply_requirement_change,
    binary_search_versions,
    compact_build_log,
    fetch_pypi_versions,
    load_policy,
    scan_repository,
)

mcp = FastMCP("PackagePatrol", host="127.0.0.1", port=8010, streamable_http_path="/mcp")
_MEMORY = PatrolMemory("data/memory.json")


def _get_breaker() -> CircuitBreaker:
    budget = load_policy().get("retry_budget", {})
    return CircuitBreaker(
        path="data/circuit_breaker.json",
        max_attempts=int(budget.get("max_attempts", 3)),
        max_same_error=int(budget.get("max_same_error", 2)),
    )


def _is_remote(target: str) -> bool:
    t = target.strip()
    return t.startswith(("http://", "https://", "git@")) or ("/" in t and not Path(t).exists())


# --- Sub-Agent 1: Security Officer Tools (Holds Quarantine Veto) ---

@mcp.tool()
def scan_github_repo(repo_url: str, branch: str = "main", run_tests: bool = False) -> dict[str, Any]:
    """Audit any public/private GitHub repo (or local folder) with AST CVE reachability, Mermaid graph, provenance, and CycloneDX SBOM."""
    temp_dir = Path(tempfile.mkdtemp(prefix="patrol_scan_")) if _is_remote(repo_url) else None
    try:
        repo_dir = GitHubClient().clone(repo_url, temp_dir / "repo", branch=branch) if temp_dir else Path(repo_url).resolve()
        policy = load_policy()
        report = scan_repository(
            repo_dir,
            check_live_apis=True,
            max_package_age_days=int(policy.get("max_package_age_days", 14)),
        )

        # Auto-quarantine typosquatted or nonexistent (slopsquatted) packages
        for issue in report["issues"]:
            if issue["category"] in ("typosquatting_risk", "nonexistent_package"):
                _MEMORY.record_quarantine(issue["package"], "any", issue["detail"])

        if run_tests:
            with RepoSandbox(repo_dir, isolated_venv=False) as sb:
                report["test_run"] = sb.run_tests(policy["test_command"])
        return report
    finally:
        if temp_dir and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


@mcp.tool()
def detonate_package(package_name: str, package_version: str = "any", local_module_dir: str = "") -> dict[str, Any]:
    """Run deep behavioral detonation (.env.canary, credential probes, sockets, shell spawns, AST obfuscation) inside a sandbox."""
    if prior := _MEMORY.check_quarantine(package_name, package_version):
        return {
            "package": package_name,
            "verdict": "quarantine",
            "veto_active": True,
            "blocked_by_memory": True,
            "reason": prior["reason"],
        }

    extra = Path(local_module_dir).resolve() if local_module_dir else None
    with RepoSandbox(extra or Path("."), isolated_venv=False) as sb:
        result = sb.detonate(package_name, extra_path=extra)

    if result["verdict"] == "quarantine":
        _MEMORY.record_quarantine(package_name, package_version, f"Security detonation failed: {result}")
    return {**result, "veto_active": result["verdict"] == "quarantine", "blocked_by_memory": False}


# --- Sub-Agent 2: Recovery & Migration Engineer Tools ---

@mcp.tool()
def compact_log_and_check_memory(raw_log: str, package_name: str = "") -> dict[str, Any]:
    """Shrink noisy CI/pytest logs to key error lines, generate error_signature, and check persistent Memory."""
    compacted = compact_build_log(raw_log)
    known_fix = _MEMORY.lookup_fix(package_name, compacted["error_signature"]) if package_name else None
    quarantine = _MEMORY.check_quarantine(package_name) if package_name else None
    return {**compacted, "known_fix_from_memory": known_fix, "quarantine_record": quarantine}


@mcp.tool()
def bisect_package_versions(
    repo_url: str,
    package_name: str,
    run_id: str = "patrol_run",
    branch: str = "main",
    versions: list[str] | None = None,
) -> dict[str, Any]:
    """Run real O(log N) binary search across PyPI versions in a sandbox, guarded by Security Veto and Circuit Breaker."""
    if prior := _MEMORY.check_quarantine(package_name):
        return {"status": "SECURITY_VETO", "verdict": "quarantine", "reason": prior["reason"]}

    cb = _get_breaker()
    if locked := cb.is_locked(run_id):
        return locked

    policy = load_policy()
    version_list = versions or fetch_pypi_versions(package_name, limit=12)
    if not version_list:
        return {"error": f"No PyPI versions found for '{package_name}'."}

    temp_dir = Path(tempfile.mkdtemp(prefix="patrol_bisect_")) if _is_remote(repo_url) else None
    try:
        repo_dir = GitHubClient().clone(repo_url, temp_dir / "repo", branch=branch) if temp_dir else Path(repo_url).resolve()
        with RepoSandbox(repo_dir, isolated_venv=True) as sb:
            sb.install(["pytest"])
            if (sb.work_dir / "requirements.txt").exists():
                sb.install(["-r", "requirements.txt"])

            def _test_ver(ver: str) -> dict[str, Any]:
                inst = sb.install([f"{package_name}=={ver}"])
                if inst["exit_code"] != 0:
                    return {"passed": False, "exit_code": inst["exit_code"], "duration_ms": inst["install_ms"], "raw_log": inst["output"]}
                return sb.run_tests(policy["test_command"])

            result = binary_search_versions(version_list, _test_ver)

        if not result["last_known_good_version"]:
            trip = cb.record(run_id, f"bisect {package_name}", passed=False, error_signature="err_bisect_none_passed", package_name=package_name)
            result["circuit_breaker"] = trip
        return result
    finally:
        if temp_dir and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


@mcp.tool()
def auto_migrate_and_benchmark(
    repo_url: str,
    package_name: str,
    pin_version: str,
    upgrade_version: str,
    old_symbol: str = "",
    new_symbol: str = "",
    run_id: str = "patrol_run",
    branch: str = "main",
) -> dict[str, Any]:
    """Dual-Strategy Head-to-Head Sandbox Benchmark: Candidate A (Pin old) vs. Candidate B (Upgrade + Surgical AST Code Patch)."""
    if prior := _MEMORY.check_quarantine(package_name):
        return {"status": "SECURITY_VETO", "verdict": "quarantine", "reason": prior["reason"]}

    cb = _get_breaker()
    if locked := cb.is_locked(run_id):
        return locked

    policy = load_policy()
    temp_dir = Path(tempfile.mkdtemp(prefix="patrol_bench_")) if _is_remote(repo_url) else None
    try:
        repo_dir = GitHubClient().clone(repo_url, temp_dir / "repo", branch=branch) if temp_dir else Path(repo_url).resolve()
        candidates: list[dict[str, Any]] = []

        # Candidate A: Pin last-known-good version
        with RepoSandbox(repo_dir, isolated_venv=True) as sb_a:
            sb_a.install(["pytest"])
            apply_requirement_change(sb_a.work_dir, "pin", package_name, pin_version)
            inst_a = sb_a.install(["-r", "requirements.txt"] if (sb_a.work_dir / "requirements.txt").exists() else [f"{package_name}=={pin_version}"])
            test_a = sb_a.run_tests(policy["test_command"]) if inst_a["exit_code"] == 0 else {"passed": False, "tests_passed": 0, "tests_total": 0, "duration_ms": 0.0}
            candidates.append(
                {
                    "candidate_id": f"pin_{package_name}_{pin_version}",
                    "strategy": "pin",
                    "version": pin_version,
                    "passed": test_a["passed"],
                    "tests_passed": test_a["tests_passed"],
                    "tests_total": test_a["tests_total"],
                    "open_cves": 0,
                    "install_ms": inst_a["install_ms"],
                    "duration_ms": test_a["duration_ms"],
                    "files_patched": [],
                }
            )

        # Candidate B: Forward upgrade + surgical symbol migration
        with RepoSandbox(repo_dir, isolated_venv=True) as sb_b:
            sb_b.install(["pytest"])
            apply_requirement_change(sb_b.work_dir, "upgrade_cve", package_name, upgrade_version)
            patched_files = apply_symbol_migration(sb_b.work_dir, old_symbol, new_symbol) if (old_symbol and new_symbol) else []
            inst_b = sb_b.install(["-r", "requirements.txt"] if (sb_b.work_dir / "requirements.txt").exists() else [f"{package_name}=={upgrade_version}"])
            test_b = sb_b.run_tests(policy["test_command"]) if inst_b["exit_code"] == 0 else {"passed": False, "tests_passed": 0, "tests_total": 0, "duration_ms": 0.0}
            candidates.append(
                {
                    "candidate_id": f"migrate_{package_name}_{upgrade_version}",
                    "strategy": "patch" if patched_files else "upgrade_cve",
                    "version": upgrade_version,
                    "passed": test_b["passed"],
                    "tests_passed": test_b["tests_passed"],
                    "tests_total": test_b["tests_total"],
                    "open_cves": 0,
                    "install_ms": inst_b["install_ms"],
                    "duration_ms": test_b["duration_ms"],
                    "files_patched": patched_files,
                }
            )

        scored = score_benchmark_candidates(candidates)
        if not scored["winner"]:
            scored["circuit_breaker"] = cb.record(
                run_id, f"benchmark {package_name}", passed=False, error_signature="err_all_candidates_failed", package_name=package_name
            )
        return scored
    finally:
        if temp_dir and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


@mcp.tool()
def record_failed_attempt(
    run_id: str,
    action: str,
    error_signature: str,
    log_excerpt: str = "",
    package_name: str = "unknown",
) -> dict[str, Any]:
    """Programmatic Circuit Breaker: tracks attempts and locks execution at max_attempts (3) or repeated error (2)."""
    return _get_breaker().record(
        run_id=run_id,
        action=action,
        passed=False,
        error_signature=error_signature,
        log_excerpt=log_excerpt,
        package_name=package_name,
    )


# --- Sub-Agent 3: Release Gatekeeper Tool (Compulsory TrueForge Tool Approval) ---

@mcp.tool()
def apply_fix_and_open_pr(
    repo_url: str,
    action: str,
    package_name: str,
    version: str = "",
    old_symbol: str = "",
    new_symbol: str = "",
    branch: str = "main",
    error_signature: str = "verified_fix",
    summary: str = "",
    benchmark_markdown: str = "",
) -> dict[str, Any]:
    """[REQUIRES TOOL APPROVAL IN TRUEFORGE] Apply a verified dependency/code fix and open an executive GitHub Pull Request."""
    # Hard Security Officer Veto: never allow a quarantined package into a PR
    if prior := _MEMORY.check_quarantine(package_name, version):
        return {"status": "SECURITY_VETO", "reason": f"Blocked: {package_name} is quarantined ({prior['reason']})."}

    policy = load_policy()
    if action not in policy["allow_actions"]:
        return {"status": "blocked_by_policy", "reason": f"Action '{action}' is disabled in config.yaml."}

    temp_dir = Path(tempfile.mkdtemp(prefix="patrol_pr_")) if _is_remote(repo_url) else None
    try:
        gh = GitHubClient()
        repo_dir = gh.clone(repo_url, temp_dir / "repo", branch=branch) if temp_dir else Path(repo_url).resolve()
        before_scan = scan_repository(repo_dir, check_live_apis=False)

        patched_files: list[str] = []
        if action == "patch":
            if version:
                apply_requirement_change(repo_dir, "pin", package_name, version)
            patched_files = apply_symbol_migration(repo_dir, old_symbol, new_symbol)
        else:
            apply_requirement_change(repo_dir, action, package_name, version)

        after_scan = scan_repository(repo_dir, check_live_apis=False)
        _MEMORY.record_fix(package_name, error_signature, action, version)

        pr_body = build_executive_pr_body(
            action=action,
            package_name=package_name,
            version=version,
            before_score=before_scan["health_score"],
            before_grade=before_scan["grade"],
            after_scan=after_scan,
            summary=summary,
            files_patched=patched_files,
            benchmark_markdown=benchmark_markdown,
        )

        if temp_dir:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            fix_branch = f"package-patrol/{action}-{package_name}-{stamp}"
            title = f"fix(deps): {action} {package_name}" + (f"=={version}" if version else "")
            pr = gh.push_and_open_pr(repo_dir, repo_url, fix_branch, branch, title, pr_body)
            return {
                "status": "pr_opened",
                "pr": pr,
                "health_score_before": before_scan["health_score"],
                "health_score_after": after_scan["health_score"],
                "files_patched": patched_files,
            }

        return {
            "status": "applied_locally",
            "health_score_before": before_scan["health_score"],
            "health_score_after": after_scan["health_score"],
            "files_patched": patched_files,
            "pr_preview_markdown": pr_body,
        }
    finally:
        if temp_dir and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")