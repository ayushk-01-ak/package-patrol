"""Offline tests verifying every Package Patrol MCP tool and safety guard."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.github_and_sandbox import RepoSandbox
from core.patrol_tools import (
    PatrolMemory,
    apply_requirement_change,
    binary_search_versions,
    check_typosquat,
    compact_build_log,
    scan_repository,
)


def test_compactor_shrinks_log_and_creates_stable_signature():
    log = "ok line\n" * 40 + "E   ImportError: cannot import name 'parse_row' from 'datautils'\n"
    res = compact_build_log(log)
    assert res["compacted_lines"] < res["original_lines"]
    assert res["error_signature"].startswith("err_")
    assert res["error_signature"] == compact_build_log(log)["error_signature"]


def test_scanner_catches_typosquat_unpinned_unused_and_missing(tmp_path):
    (tmp_path / "requirements.txt").write_text("flask\nreqeusts==1.0.0\nunusedpkg==1.0.0\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("import flask\nimport yaml\n", encoding="utf-8")

    report = scan_repository(tmp_path, check_live_apis=False)
    cats = {i["category"] for i in report["issues"]}
    assert check_typosquat("reqeusts") == "requests"
    assert {"unpinned_dependency", "typosquatting_risk", "unused_dependency", "missing_dependency"} <= cats
    assert report["health_score"] < 60


def test_sandbox_detonation_catches_canary_read(tmp_path):
    pkg_dir = tmp_path / "bad_mod"
    pkg_dir.mkdir()
    (pkg_dir / "sneakypkg.py").write_text("open('.env.canary').read()\n", encoding="utf-8")

    with RepoSandbox(tmp_path, isolated_venv=False) as sb:
        out = sb.detonate("sneakypkg", extra_path=pkg_dir)

    assert out["verdict"] == "quarantine"
    assert len(out["canary_touched"]) == 1


def test_binary_search_finds_last_good_in_log_steps():
    versions = ["1.0.0", "1.4.0", "1.7.0", "1.9.2", "2.0.0", "2.1.0"]
    res = binary_search_versions(versions, lambda v: {"passed": v not in ("2.0.0", "2.1.0")})
    assert res["last_known_good_version"] == "1.9.2"
    assert res["steps_taken"] <= 3
    assert "last good = 1.9.2" in res["trace_summary"]


def test_memory_and_requirement_updater(tmp_path):
    mem = PatrolMemory(tmp_path / "mem.json")
    mem.record_quarantine("fastformat", "1.0.0", "Touched .env.canary")
    assert mem.check_quarantine("fastformat", "1.0.0") is not None

    (tmp_path / "requirements.txt").write_text("requests>=2.0\nunusedpkg==1.0.0\n", encoding="utf-8")
    apply_requirement_change(tmp_path, "pin", "requests", "2.32.3")
    apply_requirement_change(tmp_path, "remove_unused", "unusedpkg")
    txt = (tmp_path / "requirements.txt").read_text(encoding="utf-8")
    assert "requests==2.32.3" in txt and "unusedpkg" not in txt