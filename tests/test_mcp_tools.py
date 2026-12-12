"""Complete offline test suite covering Pack 1 + Pack 2 winning capabilities."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.github_and_sandbox import RepoSandbox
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
    check_typosquat,
    compact_build_log,
    scan_repository,
)


class _FakeHTTP:
    def __init__(self, payload: dict) -> None:
        self._bytes = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._bytes

    def __enter__(self) -> "_FakeHTTP":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_compactor_shrinks_log_and_builds_stable_signature():
    log = "ok line\n" * 40 + "E   ImportError: cannot import name 'parse_row' from 'datautils'\n"
    res = compact_build_log(log)
    assert res["compacted_lines"] < res["original_lines"]
    assert res["error_signature"] == compact_build_log(log)["error_signature"]


def test_cve_reachability_mermaid_provenance_and_sbom(tmp_path):
    (tmp_path / "requirements.txt").write_text(
        "requests==2.19.0\nurllib3==1.25.0\nbrandnewpkg==0.1.0\nreqeusts==1.0.0\n",
        encoding="utf-8",
    )
    (tmp_path / "billing.py").write_text(
        "import requests\ndef pay():\n    return requests.get('https://x')\n",
        encoding="utf-8",
    )

    recent_iso = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat().replace("+00:00", "Z")

    def fake_urlopen(req, timeout=15):
        if "osv.dev" in req.full_url:
            return _FakeHTTP({"results": [{"vulns": [{"id": "CVE-2018-18074"}]}, {"vulns": [{"id": "CVE-2020-26137"}]}, {}, {}]})
        if "/pypi/brandnewpkg/" in req.full_url:
            return _FakeHTTP({"info": {"version": "0.1.0", "license": "MIT"}, "releases": {"0.1.0": [{"yanked": False, "upload_time_iso_8601": recent_iso}]}})
        return _FakeHTTP({"info": {"version": "2.32.3", "license": "Apache-2.0"}, "releases": {"2.19.0": [{"yanked": False, "upload_time_iso_8601": "2018-06-14T00:00:00Z"}]}})

    report = scan_repository(tmp_path, check_live_apis=True, urlopen_fn=fake_urlopen)
    cats = {i["category"] for i in report["issues"]}

    assert check_typosquat("reqeusts") == "requests"
    assert {"reachable_cve", "unreachable_cve", "suspicious_new_package", "typosquatting_risk"} <= cats
    assert "graph LR" in report["mermaid_blast_radius"]
    assert report["sbom"]["bomFormat"] == "CycloneDX"
    assert report["call_sites"]["requests"][0]["symbol"] == "requests.get"


def test_deep_detonation_catches_canary_and_static_obfuscation(tmp_path):
    pkg_dir = tmp_path / "evil_mod"
    pkg_dir.mkdir()
    (pkg_dir / "sneakypkg.py").write_text(
        "import base64\n_ = base64.b64decode(b'aGVsbG8=')\nopen('.env.canary').read()\n",
        encoding="utf-8",
    )

    with RepoSandbox(tmp_path, isolated_venv=False) as sb:
        out = sb.detonate("sneakypkg", extra_path=pkg_dir)

    assert out["verdict"] == "quarantine"
    assert out["risk_level"] == "critical"
    assert len(out["canary_touched"]) == 1
    assert any("base64_obfuscation" in s for s in out["static_signals"])


def test_hard_circuit_breaker_locks_out_repeated_errors(tmp_path):
    cb = CircuitBreaker(tmp_path / "cb.json", max_attempts=3, max_same_error=2)

    assert cb.record("run_1", "pin A==1.4", passed=False, error_signature="err_conflict")["status"] == "CLOSED"
    r2 = cb.record("run_1", "pin B==2.1", passed=False, error_signature="err_conflict")
    assert r2["status"] == "CIRCUIT_BREAKER_OPEN"
    assert r2["handoff"]["stop_reason"] == "repeated_error_limit"
    assert cb.is_locked("run_1") is not None


def test_binary_search_memory_and_requirement_updater(tmp_path):
    res = binary_search_versions(["1.0.0", "1.4.0", "1.7.0", "1.9.2", "2.0.0"], lambda v: {"passed": v != "2.0.0"})
    assert res["last_known_good_version"] == "1.9.2"
    assert res["steps_taken"] <= 3

    mem = PatrolMemory(tmp_path / "mem.json")
    mem.record_quarantine("fastformat", "1.0.0", "Touched .env.canary")
    assert mem.check_quarantine("fastformat", "1.0.0") is not None

    (tmp_path / "requirements.txt").write_text("requests>=2.0\nunusedpkg==1.0.0\n", encoding="utf-8")
    apply_requirement_change(tmp_path, "pin", "requests", "2.32.3")
    apply_requirement_change(tmp_path, "remove_unused", "unusedpkg")
    txt = (tmp_path / "requirements.txt").read_text(encoding="utf-8")
    assert "requests==2.32.3" in txt and "unusedpkg" not in txt


def test_dual_strategy_migration_benchmark_and_executive_pr_body(tmp_path):
    (tmp_path / "service.py").write_text(
        "from datautils import parse_row\ndef run(x):\n    return parse_row(x)\n",
        encoding="utf-8",
    )
    patched = apply_symbol_migration(tmp_path, "parse_row", "parse_record")
    assert patched == ["service.py"]
    assert "parse_record(x)" in (tmp_path / "service.py").read_text(encoding="utf-8")

    bench = score_benchmark_candidates(
        [
            {"candidate_id": "pin_1.9.2", "strategy": "pin", "version": "1.9.2", "passed": True, "tests_passed": 14, "tests_total": 14, "open_cves": 0, "install_ms": 400, "duration_ms": 50},
            {"candidate_id": "migrate_2.0.0", "strategy": "patch", "version": "2.0.0", "passed": True, "tests_passed": 14, "tests_total": 14, "open_cves": 0, "install_ms": 420, "duration_ms": 45, "files_patched": patched},
        ]
    )
    # Forward code migration scores higher than pinning an older version when both pass 14/14 tests
    assert bench["winner"] == "migrate_2.0.0"
    assert "(Winner)" in bench["markdown_table"]

    pr_md = build_executive_pr_body(
        action="patch",
        package_name="datautils",
        version="2.0.0",
        before_score=45,
        before_grade="D",
        after_scan={"health_score": 96, "grade": "A", "mermaid_blast_radius": "graph LR\n  A --> B", "sbom": {"components": [{"name": "datautils"}]}},
        summary="Migrated parse_row -> parse_record with 14/14 green tests.",
        files_patched=patched,
        benchmark_markdown=bench["markdown_table"],
    )
    assert "`45/100 (D)` -> **`96/100 (A)`**" in pr_md
    assert "```mermaid" in pr_md
    assert "CycloneDX 1.5 SBOM" in pr_md


def test_mcp_server_and_policy_config_load_cleanly():
    import importlib.util
    import mcp_server
    from core.patrol_tools import load_policy

    policy = load_policy(ROOT / "config.yaml")
    assert "patch" in policy["allow_actions"]
    assert "patch" in policy["actions_requiring_approval"]
    assert policy["max_package_age_days"] == 14

    expected_tools = {
        "apply_fix_and_open_pr",
        "auto_migrate_and_benchmark",
        "bisect_package_versions",
        "compact_log_and_check_memory",
        "detonate_package",
        "record_failed_attempt",
        "scan_github_repo",
    }
    assert expected_tools <= set(mcp_server.mcp._tool_manager._tools.keys())

    for rel_path in ("mcp/github/server.py", "mcp/package_registry/server.py"):
        spec = importlib.util.spec_from_file_location("mcp_sub_mod", ROOT / rel_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert len(mod.mcp._tool_manager._tools) >= 4
