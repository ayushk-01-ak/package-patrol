"""Agent 3: Bisect Agent.

Interprets Backend's version-bisect test results and recommends the safest
recovery strategy in strict priority order:
1. pin  2. patch  3. alternative  4. remove (only if unused + green tests)

IMPORTANT: Backend owns actual package installation and pytest execution.
This agent NEVER claims a version works without real test evidence.
"""

from __future__ import annotations

import json
from typing import Any

from agents.model_config import ModelRouter

VALID_STRATEGIES = ("pin", "patch", "alternative", "remove", "escalate")

BISECT_SYSTEM_PROMPT = """You are the Bisect Recovery Agent for Package Patrol.
You interpret real test results supplied by the backend bisect engine. You never run installs or tests yourself.

Strict repair priority order:
1. "pin": A previous version passed all tests (tests_passed == tests_total > 0). Prefer pinning to the newest working version.
2. "patch": No older version is usable, or an API rename can be cleanly patched in calling code.
3. "alternative": Neither pinning nor patching resolves the breakage; suggest evaluating a safe alternative package.
4. "remove": ONLY allowed when backend confirms is_unused_package is true AND tests pass without it.
5. "escalate": Retry budget exhausted, repeated error detected, or no valid recovery path exists.

Non-negotiable rules:
- NEVER claim a version works unless candidate_results shows exit_code == 0 and tests_passed == tests_total > 0.
- Base your reasoning ONLY on the supplied test results.
- Return ONLY a valid JSON object with these exact keys:
  {
    "recommended_strategy": "pin | patch | alternative | remove | escalate",
    "last_known_good_version": "version_string_or_null",
    "reasoning": "One or two concise sentences grounded in the test evidence."
  }
"""


def build_bisect_user_prompt(bisect_input: dict[str, Any]) -> str:
    """Build the structured user prompt from Backend's bisect evidence."""
    return (
        "Recommend the next recovery strategy based ONLY on these real bisect test results. "
        "Return ONLY JSON.\n\n"
        f"{json.dumps(bisect_input, indent=2)}"
    )


def _find_verified_good_version(candidate_results: list[dict[str, Any]]) -> str | None:
    """Return the first candidate version with real passing test evidence."""
    for item in candidate_results:
        if not isinstance(item, dict):
            continue
        exit_code = item.get("exit_code")
        passed = item.get("tests_passed")
        total = item.get("tests_total")
        version = item.get("version")
        if (
            version
            and exit_code == 0
            and isinstance(passed, int)
            and isinstance(total, int)
            and total > 0
            and passed == total
        ):
            return str(version)
    return None


def run_bisect_analysis(
    run_id: str,
    bisect_input: dict[str, Any],
    router: Any = None,
) -> dict[str, Any]:
    """Evaluate bisect test evidence and return a contract-valid bisect_result dict."""
    pkg_name = str(bisect_input.get("package_name") or "unknown")
    attempt_number = int(bisect_input.get("attempt_number", 1))
    max_attempts = int(bisect_input.get("max_attempts", 3))
    current_sig = str(bisect_input.get("current_error_signature") or "")
    prev_sigs = [str(s) for s in (bisect_input.get("previous_error_signatures") or [])]
    candidate_results = bisect_input.get("candidate_results") or []
    is_unused = bool(bisect_input.get("is_unused_package", False))

    # Deterministic check 1: Repeated error signature (same error twice -> STOP)
    repeated_error = bool(
        current_sig and not current_sig.startswith("err_empty") and current_sig in prev_sigs
    )
    if repeated_error:
        return {
            "run_id": run_id,
            "package_name": pkg_name,
            "last_known_good_version": None,
            "recommended_strategy": "escalate",
            "attempt_number": attempt_number,
            "max_attempts": max_attempts,
            "repeated_error_detected": True,
            "verified_by_tests": False,
            "reasoning": (
                f"Stopped immediately: error signature {current_sig} repeated twice. "
                "Human intervention required."
            ),
            "stop_reason": "repeated_error_twice",
        }

    # Deterministic check 2: 3-attempt retry budget exhausted -> STOP
    verified_version = _find_verified_good_version(candidate_results)
    if attempt_number >= max_attempts and verified_version is None and not is_unused:
        return {
            "run_id": run_id,
            "package_name": pkg_name,
            "last_known_good_version": None,
            "recommended_strategy": "escalate",
            "attempt_number": attempt_number,
            "max_attempts": max_attempts,
            "repeated_error_detected": False,
            "verified_by_tests": False,
            "reasoning": (
                f"Stopped after {attempt_number}/{max_attempts} failed attempts with no "
                "passing candidate version. Producing handoff report for human review."
            ),
            "stop_reason": "max_attempts_reached",
        }

    # Ask the reasoning LLM to interpret the evidence
    active_router = router or ModelRouter()
    llm_response = active_router.call_json(
        role="reasoning",
        system_prompt=BISECT_SYSTEM_PROMPT,
        user_prompt=build_bisect_user_prompt(bisect_input),
        required_keys=["recommended_strategy", "reasoning"],
    )

    llm_data = llm_response.get("data") if llm_response.get("ok") else None

    if isinstance(llm_data, dict):
        strategy = str(llm_data.get("recommended_strategy", "escalate")).strip().lower()
        if strategy not in VALID_STRATEGIES:
            strategy = "escalate"
        reasoning = str(llm_data.get("reasoning", "")).strip()
    else:
        # Fallback if LLM is unavailable: use deterministic evidence directly
        if verified_version:
            strategy = "pin"
            reasoning = f"Tests passed with {pkg_name}=={verified_version}; pinning restores a green build."
        elif is_unused:
            strategy = "remove"
            reasoning = f"{pkg_name} is unused according to AST reachability check; removal recommended."
        else:
            strategy = "escalate"
            reasoning = "Model unavailable and no passing version was verified; escalating to human."

    # Guard 3: Never allow 'remove' unless Backend confirmed package is unused
    if strategy == "remove" and not is_unused:
        strategy = "pin" if verified_version else "escalate"

    # Guard 4: Never claim verified_by_tests=True without real passing test evidence
    verified_by_tests = verified_version is not None
    if strategy == "pin" and not verified_by_tests:
        strategy = "escalate"
        reasoning = (
            "Cannot recommend pinning because no candidate version has passing test evidence."
        )

    stop_reason = "unrecoverable_conflict" if strategy == "escalate" else None

    return {
        "run_id": run_id,
        "package_name": pkg_name,
        "last_known_good_version": verified_version,
        "recommended_strategy": strategy,
        "attempt_number": attempt_number,
        "max_attempts": max_attempts,
        "repeated_error_detected": False,
        "verified_by_tests": verified_by_tests,
        "reasoning": reasoning or "Decision based on backend bisect test evidence.",
        "stop_reason": stop_reason,
    }