"""Agent 2: Detonation Agent.

Interprets security telemetry recorded by Backend's isolated sandbox and
recommends 'safe', 'quarantine', or 'needs_human_review' matching
contracts/detonation_result.json.

IMPORTANT: This agent NEVER installs or executes untrusted packages itself.
All sandbox execution and syscall/file/network monitoring belong to Backend.
"""

from __future__ import annotations

import json
from typing import Any

from agents.model_config import ModelRouter

VALID_VERDICTS = ("safe", "quarantine", "needs_human_review")
VALID_RISK_LEVELS = ("low", "medium", "high", "unknown")

# File patterns that a normal Python package should NEVER touch during install/import
_SENSITIVE_FILE_MARKERS = (
    ".env",
    "canary",
    "id_rsa",
    ".ssh",
    ".aws",
    "credentials",
    "secret",
    "token",
    "/etc/passwd",
)

DETONATION_SYSTEM_PROMPT = """You are the Detonation Security Analyst Agent for Package Patrol.
You ONLY inspect telemetry logs already collected by the backend sandbox. You never execute code.

Your job is to decide whether a package is safe to continue to repair/bisect, or must be quarantined.

Decision rules:
1. "quarantine" (risk_level: "high", recommended_action: "quarantine_and_stop"):
   - Any access to bait/canary files (e.g., .env.canary) or secret/credential files.
   - Any unexpected outbound network connection during package install or import.
   - Suspicious file writes outside standard temp/package directories or clear obfuscated exfiltration behavior.
2. "needs_human_review" (risk_level: "medium", recommended_action: "pause_for_human_review"):
   - Obfuscation signals exist (like base64/exec/eval) without clear file/network proof, OR telemetry is incomplete.
3. "safe" (risk_level: "low", recommended_action: "proceed_to_bisect"):
   - Sandbox ran cleanly with zero canary access, zero sensitive file access, zero unexpected network calls, and no suspicious behavior.

Strict rules:
- NEVER claim a package is safe if telemetry is missing or suspicious evidence exists.
- Base your summary ONLY on the supplied telemetry fields.
- Return ONLY a valid JSON object with these exact keys:
  {
    "verdict": "safe | quarantine | needs_human_review",
    "risk_level": "low | medium | high | unknown",
    "evidence_summary": "One or two clear sentences summarizing the sandbox evidence.",
    "recommended_action": "proceed_to_bisect | quarantine_and_stop | pause_for_human_review"
  }
"""


def build_detonation_user_prompt(telemetry: dict[str, Any]) -> str:
    """Build the structured user prompt from Backend sandbox telemetry."""
    return (
        "Analyze the following isolated sandbox detonation telemetry and return ONLY JSON.\n\n"
        f"{json.dumps(telemetry, indent=2)}"
    )


def _dedupe_strings(items: list[Any]) -> list[str]:
    """Return unique non-empty strings while keeping original order."""
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        text = str(item).strip()
        if text and text not in seen:
            seen.add(text)
            result.append(text)
    return result


def _inspect_hard_signals(telemetry: dict[str, Any]) -> dict[str, Any]:
    """Deterministic Python check for high-risk sandbox behavior."""
    canary_touched = _dedupe_strings(telemetry.get("canary_files_touched") or [])
    files_read = _dedupe_strings(telemetry.get("files_read") or [])
    files_written = _dedupe_strings(telemetry.get("files_written") or [])
    network_attempts = _dedupe_strings(telemetry.get("network_attempts") or [])
    obfuscation_signals = _dedupe_strings(telemetry.get("obfuscation_signals") or [])

    suspicious_files = list(canary_touched)
    for path in files_read + files_written:
        lower = path.lower()
        if any(marker in lower for marker in _SENSITIVE_FILE_MARKERS):
            if path not in suspicious_files:
                suspicious_files.append(path)

    canary_accessed = bool(canary_touched) or any(
        "canary" in f.lower() for f in suspicious_files
    )
    hard_quarantine = bool(canary_accessed or suspicious_files or network_attempts)

    return {
        "canary_accessed": canary_accessed,
        "suspicious_files": suspicious_files,
        "suspicious_network": network_attempts,
        "obfuscation_signals": obfuscation_signals,
        "hard_quarantine": hard_quarantine,
    }


def _default_evidence_summary(signals: dict[str, Any]) -> str:
    """Build a factual summary when the LLM is unavailable or overridden."""
    reasons: list[str] = []
    if signals["canary_accessed"]:
        reasons.append(f"accessed bait file(s) {signals['suspicious_files']}")
    elif signals["suspicious_files"]:
        reasons.append(f"accessed sensitive file(s) {signals['suspicious_files']}")
    if signals["suspicious_network"]:
        reasons.append(f"attempted network call(s) to {signals['suspicious_network']}")
    if signals["obfuscation_signals"]:
        reasons.append(f"showed obfuscation signal(s): {signals['obfuscation_signals']}")

    if reasons:
        return "Sandbox detected suspicious behavior: " + "; ".join(reasons) + "."
    return "Sandbox recorded no sensitive file access or unexpected network activity."


def run_detonation_analysis(
    run_id: str,
    telemetry: dict[str, Any] | None,
    router: Any = None,
) -> dict[str, Any]:
    """Interpret Backend sandbox telemetry and return a detonation_result dict."""
    if not isinstance(telemetry, dict) or not telemetry:
        return {
            "run_id": run_id,
            "package_name": "unknown",
            "package_version": "unknown",
            "verdict": "needs_human_review",
            "risk_level": "unknown",
            "canary_accessed": False,
            "suspicious_files": [],
            "suspicious_network": [],
            "evidence_summary": "No sandbox detonation telemetry was provided; cannot verify safety.",
            "recommended_action": "pause_for_human_review",
        }

    pkg_name = str(telemetry.get("package_name") or "unknown")
    pkg_version = str(telemetry.get("package_version") or "unknown")

    # Guard 1: Never claim a package is safe if the sandbox did not actually run
    if telemetry.get("sandbox_executed") is False:
        return {
            "run_id": run_id,
            "package_name": pkg_name,
            "package_version": pkg_version,
            "verdict": "needs_human_review",
            "risk_level": "unknown",
            "canary_accessed": False,
            "suspicious_files": [],
            "suspicious_network": [],
            "evidence_summary": "Sandbox did not execute this package; safety cannot be verified.",
            "recommended_action": "pause_for_human_review",
        }

    signals = _inspect_hard_signals(telemetry)
    active_router = router or ModelRouter()
    user_prompt = build_detonation_user_prompt(telemetry)
    required_keys = ["verdict", "risk_level", "evidence_summary", "recommended_action"]

    llm_response = active_router.call_json(
        role="reasoning",
        system_prompt=DETONATION_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        required_keys=required_keys,
    )

    llm_data = llm_response.get("data") if llm_response.get("ok") else None

    # Guard 2: Hard deterministic security override (LLM can NEVER mark a threat safe)
    if signals["hard_quarantine"]:
        summary = (
            str(llm_data.get("evidence_summary", "")).strip()
            if isinstance(llm_data, dict)
            else ""
        )
        if not summary:
            summary = _default_evidence_summary(signals)
        return {
            "run_id": run_id,
            "package_name": pkg_name,
            "package_version": pkg_version,
            "verdict": "quarantine",
            "risk_level": "high",
            "canary_accessed": signals["canary_accessed"],
            "suspicious_files": signals["suspicious_files"],
            "suspicious_network": signals["suspicious_network"],
            "evidence_summary": summary,
            "recommended_action": "quarantine_and_stop",
        }

    # Guard 3: If LLM fails on a clean/obfuscated package, NEVER blindly claim 'safe'
    if not isinstance(llm_data, dict):
        return {
            "run_id": run_id,
            "package_name": pkg_name,
            "package_version": pkg_version,
            "verdict": "needs_human_review",
            "risk_level": "medium" if signals["obfuscation_signals"] else "unknown",
            "canary_accessed": False,
            "suspicious_files": [],
            "suspicious_network": [],
            "evidence_summary": (
                f"{_default_evidence_summary(signals)} "
                "Model analysis was unavailable; human review required before proceeding."
            ),
            "recommended_action": "pause_for_human_review",
        }

    verdict = str(llm_data.get("verdict", "needs_human_review")).strip().lower()
    if verdict not in VALID_VERDICTS:
        verdict = "needs_human_review"

    # If obfuscation was flagged without file/network proof, prevent an automatic 'safe'
    if signals["obfuscation_signals"] and verdict == "safe":
        verdict = "needs_human_review"

    risk_level = str(llm_data.get("risk_level", "unknown")).strip().lower()
    if risk_level not in VALID_RISK_LEVELS:
        risk_level = "low" if verdict == "safe" else "medium"

    if verdict == "quarantine":
        recommended_action = "quarantine_and_stop"
    elif verdict == "safe":
        recommended_action = "proceed_to_bisect"
    else:
        recommended_action = "pause_for_human_review"

    summary = str(llm_data.get("evidence_summary", "")).strip() or _default_evidence_summary(signals)

    return {
        "run_id": run_id,
        "package_name": pkg_name,
        "package_version": pkg_version,
        "verdict": verdict,
        "risk_level": risk_level,
        "canary_accessed": False,
        "suspicious_files": [],
        "suspicious_network": [],
        "evidence_summary": summary,
        "recommended_action": recommended_action,
    }