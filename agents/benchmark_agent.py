"""Agent 4: Benchmark Agent.

Scores working recovery candidates on real backend-measured compile time,
response time, and output accuracy (unit tests + golden outputs) matching
contracts/benchmark_result.json.

IMPORTANT: Never fabricates benchmark metrics. All math is deterministic Python;
the LLM only writes the concise human-readable recommendation summary.
"""

from __future__ import annotations

import json
from typing import Any

from agents.model_config import ModelRouter

BENCHMARK_SYSTEM_PROMPT = """You are the Benchmark Analyst Agent for Package Patrol.
You summarize pre-calculated benchmark scores for working dependency-repair candidates.

Strict rules:
- NEVER invent, estimate, or alter any numbers (compile_time_ms, response_time_ms, tests_passed, score).
- Use ONLY the supplied scored candidates and winner.
- Write a crisp 1-2 sentence explanation a developer can read in under 10 seconds.
- Return ONLY a valid JSON object with this exact key:
  {
    "reasoning": "Concise comparison explaining why the winner won (or why evidence is insufficient)."
  }
"""


def _has_complete_metrics(candidate: dict[str, Any]) -> bool:
    """Return True only if all required benchmark numbers are present and valid."""
    required_nums = ("compile_time_ms", "response_time_ms", "tests_passed", "tests_total")
    for field in required_nums:
        val = candidate.get(field)
        if val is None or isinstance(val, bool) or not isinstance(val, (int, float)):
            return False
    if candidate["tests_total"] <= 0 or candidate["compile_time_ms"] < 0 or candidate["response_time_ms"] < 0:
        return False
    if not isinstance(candidate.get("golden_output_match"), bool):
        return False
    return True


def _score_candidates(raw_candidates: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], str | None, bool]:
    """Deterministically score candidates. Returns (scored_list, winner_id, sufficient_evidence)."""
    valid_items = [c for c in raw_candidates if isinstance(c, dict) and _has_complete_metrics(c)]
    if not valid_items:
        return [], None, False

    # Find fastest positive timings among valid candidates for fair relative scoring
    min_compile = min(max(float(c["compile_time_ms"]), 0.1) for c in valid_items)
    min_response = min(max(float(c["response_time_ms"]), 0.1) for c in valid_items)

    scored: list[dict[str, Any]] = []
    eligible_winners: list[dict[str, Any]] = []

    for c in valid_items:
        pass_ratio = c["tests_passed"] / c["tests_total"]
        accuracy_pts = (pass_ratio * 40.0) + (20.0 if c["golden_output_match"] else 0.0)

        compile_ms = max(float(c["compile_time_ms"]), 0.1)
        response_ms = max(float(c["response_time_ms"]), 0.1)
        compile_pts = 15.0 * (min_compile / compile_ms)
        response_pts = 25.0 * (min_response / response_ms)

        total_score = round(accuracy_pts + compile_pts + response_pts, 1)

        entry = {
            "candidate_id": str(c.get("candidate_id", "unknown_candidate")),
            "strategy": str(c.get("strategy", "unknown")),
            "compile_time_ms": c["compile_time_ms"],
            "response_time_ms": c["response_time_ms"],
            "tests_passed": int(c["tests_passed"]),
            "tests_total": int(c["tests_total"]),
            "golden_output_match": bool(c["golden_output_match"]),
            "score": total_score,
        }
        scored.append(entry)

        # Only candidates with 100% passing tests AND golden output match can win
        if entry["tests_passed"] == entry["tests_total"] and entry["golden_output_match"]:
            eligible_winners.append(entry)

    if not eligible_winners:
        return scored, None, False

    best = max(eligible_winners, key=lambda x: x["score"])
    return scored, best["candidate_id"], True


def run_benchmark_analysis(
    run_id: str,
    candidates: list[dict[str, Any]] | None,
    router: Any = None,
) -> dict[str, Any]:
    """Compare working candidates and return a contract-valid benchmark_result dict."""
    if not candidates or not isinstance(candidates, list):
        return {
            "run_id": run_id,
            "candidates": [],
            "winner": None,
            "sufficient_evidence": False,
            "reasoning": "No benchmark candidates were provided; cannot recommend a winner.",
        }

    scored, winner, sufficient_evidence = _score_candidates(candidates)

    if not sufficient_evidence:
        return {
            "run_id": run_id,
            "candidates": scored,
            "winner": None,
            "sufficient_evidence": False,
            "reasoning": (
                "Insufficient benchmark evidence: missing metrics or no candidate passed "
                "all unit tests and golden outputs."
            ),
        }

    # Ask LLM for a clean human-readable summary of the already-computed scores
    active_router = router or ModelRouter()
    prompt_payload = {"winner": winner, "candidates": scored}
    llm_response = active_router.call_json(
        role="reasoning",
        system_prompt=BENCHMARK_SYSTEM_PROMPT,
        user_prompt=(
            "Summarize this benchmark comparison in 1-2 sentences. Return ONLY JSON.\n\n"
            f"{json.dumps(prompt_payload, indent=2)}"
        ),
        required_keys=["reasoning"],
    )

    llm_data = llm_response.get("data") if llm_response.get("ok") else None
    if isinstance(llm_data, dict) and str(llm_data.get("reasoning", "")).strip():
        reasoning = str(llm_data["reasoning"]).strip()
    else:
        best_row = next(c for c in scored if c["candidate_id"] == winner)
        reasoning = (
            f"{winner} scored highest ({best_row['score']}/100) with 100% passing tests, "
            f"matching golden outputs, {best_row['response_time_ms']}ms response time, "
            f"and {best_row['compile_time_ms']}ms compile time."
        )

    return {
        "run_id": run_id,
        "candidates": scored,
        "winner": winner,
        "sufficient_evidence": True,
        "reasoning": reasoning,
    }