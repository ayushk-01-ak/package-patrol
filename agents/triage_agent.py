"""Agent 1: Triage Agent.

Reads a compacted build/test log and classifies the dependency failure into one
of four categories matching contracts/triage_result.json.
"""

from __future__ import annotations

import json
from typing import Any

from agents.compactor import compact_build_log
from agents.model_config import ModelRouter

VALID_ERROR_CLASSES = (
    "version_drift",
    "api_rename",
    "transitive_conflict",
    "visibility_module_error",
    "unknown",
)

# Below this confidence score, Triage flags the result for human review
CONFIDENCE_THRESHOLD = 0.70

TRIAGE_SYSTEM_PROMPT = """You are the Triage Agent for Package Patrol, a Python dependency-repair system.
Your ONLY job is to classify a failing build or test log into ONE error_class using real log evidence.

Allowed error_class values:
1. "api_rename": A function, class, or attribute was renamed, moved, or removed after an upgrade (e.g., ImportError: cannot import name 'X', AttributeError: module has no attribute 'X').
2. "version_drift": The installed package version behaves differently or fails tests/assertions/type signatures compared to what the project expects.
3. "transitive_conflict": pip or dependency resolver reports incompatible version constraints between packages (e.g., ResolutionImpossible, conflicting dependencies).
4. "visibility_module_error": A module or package cannot be imported, found, or accessed (e.g., ModuleNotFoundError, visibility/access restriction).
5. "unknown": The log is unclear, incomplete, or not a dependency error.

Strict rules:
- Base your decision ONLY on the provided log evidence. Never invent file names, versions, or errors.
- If the log is ambiguous or evidence is weak, pick "unknown" and set confidence below 0.60.
- Confidence must be a number between 0.0 and 1.0:
  * 0.85 - 1.00: Clear exception + clear package/version evidence.
  * 0.70 - 0.84: Likely classification with partial evidence.
  * 0.00 - 0.69: Ambiguous or weak evidence (triggers human review).
- Return ONLY a valid JSON object with these exact keys:
  {
    "error_class": "...",
    "confidence": 0.0,
    "affected_package": "package_name_or_null",
    "affected_version": "version_or_null",
    "evidence_lines": ["short exact line from log"],
    "reasoning": "One concise sentence explaining why."
  }
"""


def build_triage_user_prompt(
    compacted_log: dict[str, Any],
    changed_packages: list[dict[str, Any]] | None = None,
) -> str:
    """Build the structured user prompt sent to the fast LLM."""
    payload = {
        "changed_packages": changed_packages or [],
        "error_type": compacted_log.get("error_type"),
        "error_message": compacted_log.get("error_message"),
        "primary_location": compacted_log.get("primary_location"),
        "packages_detected": compacted_log.get("packages_detected", []),
        "failing_tests": compacted_log.get("failing_tests", []),
        "compacted_log": compacted_log.get("compact_text", ""),
    }
    return (
        "Classify the following compacted Python build/test failure and return ONLY JSON.\n\n"
        f"{json.dumps(payload, indent=2)}"
    )


def _clamp_confidence(raw_value: Any) -> float:
    """Safely convert model confidence to a float in [0.0, 1.0]."""
    try:
        val = float(raw_value)
    except (TypeError, ValueError):
        return 0.0
    return round(max(0.0, min(1.0, val)), 2)


def _pick_detected_package(
    compacted: dict[str, Any],
    changed_packages: list[dict[str, Any]] | None,
) -> tuple[str | None, str | None]:
    """Fallback helper to extract a package name/version from deterministic data."""
    if changed_packages:
        first = changed_packages[0]
        return first.get("name"), first.get("to") or first.get("version")
    detected = compacted.get("packages_detected") or []
    if detected:
        return detected[0].get("name"), detected[0].get("version")
    return None, None


def run_triage(
    run_id: str,
    raw_log: str | None,
    changed_packages: list[dict[str, Any]] | None = None,
    router: Any = None,
) -> dict[str, Any]:
    """Run Triage Agent and return a contract-valid triage_result dictionary."""
    compacted = compact_build_log(raw_log)
    signature = compacted["error_signature"]

    # Guard 1: Empty or missing log -> do not waste an LLM call
    if compacted["status"] == "empty_log":
        return {
            "run_id": run_id,
            "error_class": "unknown",
            "confidence": 0.0,
            "error_signature": signature,
            "affected_package": None,
            "affected_version": None,
            "evidence_lines": [],
            "reasoning": "Build log was empty or missing; human review required.",
            "needs_human_review": True,
        }

    active_router = router or ModelRouter()
    user_prompt = build_triage_user_prompt(compacted, changed_packages)
    required_keys = ["error_class", "confidence", "reasoning"]

    llm_response = active_router.call_json(
        role="fast",
        system_prompt=TRIAGE_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        required_keys=required_keys,
    )

    fallback_pkg, fallback_ver = _pick_detected_package(compacted, changed_packages)

    # Guard 2: LLM outage / missing keys / invalid JSON -> safe fallback object
    if not llm_response.get("ok") or not isinstance(llm_response.get("data"), dict):
        return {
            "run_id": run_id,
            "error_class": "unknown",
            "confidence": 0.0,
            "error_signature": signature,
            "affected_package": fallback_pkg,
            "affected_version": fallback_ver,
            "evidence_lines": compacted.get("key_lines", [])[-5:],
            "reasoning": (
                "Automated triage could not reach a model "
                f"({llm_response.get('error', 'unknown error')}); paused for human review."
            ),
            "needs_human_review": True,
        }

    data = llm_response["data"]
    error_class = str(data.get("error_class", "unknown")).strip().lower()
    if error_class not in VALID_ERROR_CLASSES:
        error_class = "unknown"

    confidence = _clamp_confidence(data.get("confidence", 0.0))

    raw_evidence = data.get("evidence_lines")
    if isinstance(raw_evidence, list) and raw_evidence:
        evidence_lines = [str(line) for line in raw_evidence[:8]]
    else:
        evidence_lines = compacted.get("key_lines", [])[-5:]

    affected_package = data.get("affected_package") or fallback_pkg
    affected_version = data.get("affected_version") or fallback_ver
    reasoning = str(data.get("reasoning", "")).strip() or "No reasoning provided."

    # Guard 3: Uncertainty rule -> low confidence or unknown error triggers human review
    needs_human_review = error_class == "unknown" or confidence < CONFIDENCE_THRESHOLD

    return {
        "run_id": run_id,
        "error_class": error_class,
        "confidence": confidence,
        "error_signature": signature,
        "affected_package": affected_package,
        "affected_version": affected_version,
        "evidence_lines": evidence_lines,
        "reasoning": reasoning,
        "needs_human_review": needs_human_review,
    }