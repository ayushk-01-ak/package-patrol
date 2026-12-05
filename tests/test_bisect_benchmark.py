"""Offline unit tests for Bisect Agent and Benchmark Agent."""

from pathlib import Path
import sys
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from agents.benchmark_agent import run_benchmark_analysis
from agents.bisect_agent import run_bisect_analysis


class FakeRouter:
    """Simple test double mimicking ModelRouter.call_json() offline."""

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


# --- Bisect Agent Tests ---

def test_bisect_pins_verified_working_version():
    bisect_input = {
        "package_name": "textutils",
        "error_class": "api_rename",
        "current_error_signature": "err_7f3a91c04b21",
        "previous_error_signatures": [],
        "attempt_number": 1,
        "max_attempts": 3,
        "candidate_results": [
            {"version": "2.0.0", "tests_passed": 0, "tests_total": 2, "exit_code": 1},
            {"version": "1.0.0", "tests_passed": 2, "tests_total": 2, "exit_code": 0},
        ],
        "is_unused_package": False,
    }
    fake = FakeRouter(
        {
            "ok": True,
            "data": {
                "recommended_strategy": "pin",
                "last_known_good_version": "1.0.0",
                "reasoning": "textutils==1.0.0 passed 2/2 tests.",
            },
        }
    )

    res = run_bisect_analysis("run_101", bisect_input, router=fake)

    assert res["recommended_strategy"] == "pin"
    assert res["last_known_good_version"] == "1.0.0"
    assert res["verified_by_tests"] is True
    assert res["stop_reason"] is None


def test_bisect_stops_immediately_on_repeated_error_signature():
    bisect_input = {
        "package_name": "textutils",
        "error_class": "transitive_conflict",
        "current_error_signature": "err_same123456",
        "previous_error_signatures": ["err_same123456"],
        "attempt_number": 2,
        "max_attempts": 3,
        "candidate_results": [],
    }
    fake = FakeRouter({"ok": True, "data": {"recommended_strategy": "pin"}})

    res = run_bisect_analysis("run_102", bisect_input, router=fake)

    assert fake.called is False
    assert res["recommended_strategy"] == "escalate"
    assert res["repeated_error_detected"] is True
    assert res["stop_reason"] == "repeated_error_twice"


def test_bisect_stops_after_three_failed_attempts():
    bisect_input = {
        "package_name": "textutils",
        "error_class": "transitive_conflict",
        "current_error_signature": "err_third999999",
        "previous_error_signatures": ["err_first111111", "err_second222222"],
        "attempt_number": 3,
        "max_attempts": 3,
        "candidate_results": [
            {"version": "1.0.0", "tests_passed": 0, "tests_total": 2, "exit_code": 1}
        ],
    }
    fake = FakeRouter({"ok": True, "data": {"recommended_strategy": "patch"}})

    res = run_bisect_analysis("run_103", bisect_input, router=fake)

    assert fake.called is False
    assert res["recommended_strategy"] == "escalate"
    assert res["stop_reason"] == "max_attempts_reached"


def test_bisect_blocks_pin_without_real_test_evidence():
    """Even if LLM recommends 'pin', Python blocks it when no version passed tests."""
    bisect_input = {
        "package_name": "textutils",
        "error_class": "api_rename",
        "current_error_signature": "err_new123456",
        "previous_error_signatures": [],
        "attempt_number": 1,
        "max_attempts": 3,
        "candidate_results": [
            {"version": "1.0.0", "tests_passed": 1, "tests_total": 2, "exit_code": 1}
        ],
    }
    hallucinating_llm = FakeRouter(
        {
            "ok": True,
            "data": {
                "recommended_strategy": "pin",
                "last_known_good_version": "1.0.0",
                "reasoning": "1.0.0 should probably work.",
            },
        }
    )

    res = run_bisect_analysis("run_104", bisect_input, router=hallucinating_llm)

    assert res["verified_by_tests"] is False
    assert res["recommended_strategy"] == "escalate"


# --- Benchmark Agent Tests ---

def test_benchmark_picks_highest_scoring_working_candidate():
    candidates = [
        {
            "candidate_id": "pin_textutils_1.0.0",
            "strategy": "pin",
            "compile_time_ms": 500,
            "response_time_ms": 20.0,
            "tests_passed": 2,
            "tests_total": 2,
            "golden_output_match": True,
        },
        {
            "candidate_id": "patch_call_textutils_2.0.0",
            "strategy": "patch",
            "compile_time_ms": 400,
            "response_time_ms": 10.0,
            "tests_passed": 2,
            "tests_total": 2,
            "golden_output_match": True,
        },
    ]
    fake = FakeRouter(
        {
            "ok": True,
            "data": {
                "reasoning": "Patching to 2.0.0 is faster on both compile and response time with 100% accuracy."
            },
        }
    )

    res = run_benchmark_analysis("run_105", candidates, router=fake)

    assert res["sufficient_evidence"] is True
    assert res["winner"] == "patch_call_textutils_2.0.0"
    assert len(res["candidates"]) == 2
    assert res["candidates"][1]["score"] == 100.0


def test_benchmark_handles_missing_metrics_without_fabricating():
    candidates = [
        {
            "candidate_id": "pin_textutils_1.0.0",
            "strategy": "pin",
            "compile_time_ms": None,
            "response_time_ms": 12.0,
            "tests_passed": 2,
            "tests_total": 2,
            "golden_output_match": True,
        }
    ]
    fake = FakeRouter({"ok": True, "data": {"reasoning": "Should not be called"}})

    res = run_benchmark_analysis("run_106", candidates, router=fake)

    assert fake.called is False
    assert res["sufficient_evidence"] is False
    assert res["winner"] is None


def test_benchmark_rejects_candidate_failing_golden_outputs():
    candidates = [
        {
            "candidate_id": "swap_otherpkg_1.0.0",
            "strategy": "alternative",
            "compile_time_ms": 100,
            "response_time_ms": 5.0,
            "tests_passed": 2,
            "tests_total": 2,
            "golden_output_match": False,
        }
    ]
    fake = FakeRouter({"ok": True, "data": {"reasoning": "Should not be called"}})

    res = run_benchmark_analysis("run_107", candidates, router=fake)

    assert res["sufficient_evidence"] is False
    assert res["winner"] is None


def test_benchmark_falls_back_cleanly_if_llm_fails():
    candidates = [
        {
            "candidate_id": "pin_textutils_1.0.0",
            "strategy": "pin",
            "compile_time_ms": 420,
            "response_time_ms": 12.4,
            "tests_passed": 2,
            "tests_total": 2,
            "golden_output_match": True,
        }
    ]
    offline_llm = FakeRouter({"ok": False, "data": None, "error": "timeout"})

    res = run_benchmark_analysis("run_108", candidates, router=offline_llm)

    assert res["sufficient_evidence"] is True
    assert res["winner"] == "pin_textutils_1.0.0"
    assert "pin_textutils_1.0.0" in res["reasoning"]