"""Offline unit tests for Triage Agent and Detonation Agent."""

from pathlib import Path
import sys
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from agents.detonation_agent import run_detonation_analysis
from agents.triage_agent import run_triage


class FakeRouter:
    """Simple test double that mimics ModelRouter.call_json() offline."""

    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response
        self.called = False

    def call_json(
        self,
        role: str,
        system_prompt: str,
        user_prompt: str,
        required_keys: list[str] | None = None,
    ) -> dict[str, Any]:
        self.called = True
        return self.response


# --- Triage Agent Tests ---

def test_triage_classifies_api_rename_correctly():
    log = (
        "Collecting textutils==2.0.0\n"
        "demo/demo_app/app.py:3: in <module>\n"
        "E   ImportError: cannot import name 'clean_text' from 'textutils'"
    )
    fake = FakeRouter(
        {
            "ok": True,
            "data": {
                "error_class": "api_rename",
                "confidence": 0.94,
                "affected_package": "textutils",
                "affected_version": "2.0.0",
                "evidence_lines": [
                    "ImportError: cannot import name 'clean_text' from 'textutils'"
                ],
                "reasoning": "clean_text was removed or renamed in textutils 2.0.0.",
            },
        }
    )

    result = run_triage("run_001", log, router=fake)

    assert result["run_id"] == "run_001"
    assert result["error_class"] == "api_rename"
    assert result["confidence"] == 0.94
    assert result["affected_package"] == "textutils"
    assert result["error_signature"].startswith("err_")
    assert result["needs_human_review"] is False


def test_triage_low_confidence_flags_human_review():
    log = "Build failed with unexpected exit code 1."
    fake = FakeRouter(
        {
            "ok": True,
            "data": {
                "error_class": "version_drift",
                "confidence": 0.45,
                "affected_package": None,
                "affected_version": None,
                "evidence_lines": ["Build failed with unexpected exit code 1."],
                "reasoning": "Log is too vague to be sure.",
            },
        }
    )

    result = run_triage("run_002", log, router=fake)

    assert result["confidence"] == 0.45
    assert result["needs_human_review"] is True


def test_triage_empty_log_skips_llm_and_flags_human():
    fake = FakeRouter({"ok": True, "data": {}})

    result = run_triage("run_003", "   \n  ", router=fake)

    assert fake.called is False
    assert result["error_class"] == "unknown"
    assert result["needs_human_review"] is True


def test_triage_handles_model_failure_gracefully():
    log = "E   ModuleNotFoundError: No module named 'textutils'"
    fake = FakeRouter({"ok": False, "data": None, "error": "All providers timed out"})

    result = run_triage("run_004", log, router=fake)

    assert result["error_class"] == "unknown"
    assert result["error_signature"].startswith("err_")
    assert result["needs_human_review"] is True


# --- Detonation Agent Tests ---

def test_detonation_quarantines_fastformat_canary_access():
    telemetry = {
        "package_name": "fastformat",
        "package_version": "1.0.0",
        "sandbox_executed": True,
        "install_exit_code": 0,
        "canary_files_touched": [".env.canary"],
        "files_read": [".env.canary"],
        "files_written": [],
        "network_attempts": [],
        "obfuscation_signals": ["base64.b64decode in __init__.py"],
    }
    fake = FakeRouter(
        {
            "ok": True,
            "data": {
                "verdict": "quarantine",
                "risk_level": "high",
                "evidence_summary": "Package read fake .env.canary bait file on import.",
                "recommended_action": "quarantine_and_stop",
            },
        }
    )

    result = run_detonation_analysis("run_005", telemetry, router=fake)

    assert result["verdict"] == "quarantine"
    assert result["risk_level"] == "high"
    assert result["canary_accessed"] is True
    assert ".env.canary" in result["suspicious_files"]
    assert result["recommended_action"] == "quarantine_and_stop"


def test_detonation_hard_guard_overrides_wrong_safe_llm_answer():
    """Even if an LLM mistakenly says 'safe', canary access MUST force quarantine."""
    telemetry = {
        "package_name": "fastformat",
        "package_version": "1.0.0",
        "sandbox_executed": True,
        "canary_files_touched": [".env.canary"],
        "files_read": [".env.canary"],
        "files_written": [],
        "network_attempts": ["http://suspicious.example.test/collect"],
    }
    buggy_llm = FakeRouter(
        {
            "ok": True,
            "data": {
                "verdict": "safe",
                "risk_level": "low",
                "evidence_summary": "Looks harmless to me.",
                "recommended_action": "proceed_to_bisect",
            },
        }
    )

    result = run_detonation_analysis("run_006", telemetry, router=buggy_llm)

    assert result["verdict"] == "quarantine"
    assert result["risk_level"] == "high"
    assert result["recommended_action"] == "quarantine_and_stop"
    assert "http://suspicious.example.test/collect" in result["suspicious_network"]


def test_detonation_approves_clean_textutils_package():
    telemetry = {
        "package_name": "textutils",
        "package_version": "1.0.0",
        "sandbox_executed": True,
        "install_exit_code": 0,
        "canary_files_touched": [],
        "files_read": ["textutils/__init__.py"],
        "files_written": [],
        "network_attempts": [],
        "obfuscation_signals": [],
    }
    fake = FakeRouter(
        {
            "ok": True,
            "data": {
                "verdict": "safe",
                "risk_level": "low",
                "evidence_summary": "Clean install with no sensitive file or network activity.",
                "recommended_action": "proceed_to_bisect",
            },
        }
    )

    result = run_detonation_analysis("run_007", telemetry, router=fake)

    assert result["verdict"] == "safe"
    assert result["risk_level"] == "low"
    assert result["canary_accessed"] is False
    assert result["recommended_action"] == "proceed_to_bisect"


def test_detonation_never_claims_safe_when_sandbox_did_not_run():
    telemetry = {
        "package_name": "textutils",
        "package_version": "2.0.0",
        "sandbox_executed": False,
    }
    fake = FakeRouter({"ok": True, "data": {"verdict": "safe"}})

    result = run_detonation_analysis("run_008", telemetry, router=fake)

    assert fake.called is False
    assert result["verdict"] == "needs_human_review"
    assert result["recommended_action"] == "pause_for_human_review"