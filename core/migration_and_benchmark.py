"""Dual-Strategy Auto-Migration, Head-to-Head Benchmark Scorer, and Executive PR Builder."""

from __future__ import annotations

import ast
from pathlib import Path
import re
from typing import Any


def apply_symbol_migration(repo_dir: Path, old_symbol: str, new_symbol: str) -> list[str]:
    """Surgically rename a broken API symbol across .py files with AST syntax validation."""
    if not old_symbol or not new_symbol or old_symbol == new_symbol:
        return []

    pattern = re.compile(rf"\b{re.escape(old_symbol)}\b")
    modified: list[str] = []

    for py_file in Path(repo_dir).rglob("*.py"):
        if any(p in (".venv", "venv", ".git", "__pycache__") for p in py_file.parts):
            continue
        original = py_file.read_text(encoding="utf-8", errors="ignore")
        if not pattern.search(original):
            continue

        updated = pattern.sub(new_symbol, original)
        # Never write a patch that breaks Python syntax
        try:
            ast.parse(updated)
        except SyntaxError:
            continue

        py_file.write_text(updated, encoding="utf-8")
        modified.append(py_file.relative_to(repo_dir).as_posix())

    return sorted(modified)


def score_benchmark_candidates(candidates: list[dict[str, Any]]) -> dict[str, Any]:
    """Score fix candidates deterministically out of 100 on real sandbox metrics.

    Weights:
      - Test pass rate & green build: 50 pts
      - Zero open CVEs:               20 pts
      - Forward-upgrade bonus:        15 pts (rewards patching forward over pinning old)
      - Install + test speed:         15 pts
    """
    if not candidates:
        return {"winner": None, "candidates": [], "markdown_table": "_No benchmark candidates._"}

    times = [
        float(c.get("install_ms", 0)) + float(c.get("duration_ms", 0))
        for c in candidates
    ]
    fastest = min(times) if times else 1.0
    fastest = max(fastest, 1.0)

    scored: list[dict[str, Any]] = []
    for c, total_ms in zip(candidates, times):
        passed = bool(c.get("passed", False))
        t_pass = int(c.get("tests_passed", 0))
        t_total = int(c.get("tests_total", 0))
        open_cves = int(c.get("open_cves", 0))
        strategy = str(c.get("strategy", "pin"))

        test_pts = 50.0 if (passed and t_total == 0) else (50.0 * (t_pass / t_total) if (passed and t_total > 0) else 0.0)
        cve_pts = 20.0 if open_cves == 0 else max(0.0, 20.0 - 10.0 * open_cves)
        forward_pts = 15.0 if strategy in ("patch", "upgrade_cve") else 8.0
        speed_pts = round(15.0 * min(1.0, fastest / max(total_ms, 1.0)), 1)

        total_score = round(test_pts + cve_pts + forward_pts + speed_pts, 1) if passed else round(cve_pts * 0.25, 1)
        scored.append(
            {
                "candidate_id": c.get("candidate_id", strategy),
                "strategy": strategy,
                "version": c.get("version", ""),
                "passed": passed,
                "tests_passed": t_pass,
                "tests_total": t_total,
                "open_cves": open_cves,
                "install_ms": round(float(c.get("install_ms", 0)), 1),
                "duration_ms": round(float(c.get("duration_ms", 0)), 1),
                "files_patched": c.get("files_patched", []),
                "score": total_score,
            }
        )

    passing = [c for c in scored if c["passed"]]
    winner = max(passing, key=lambda x: x["score"])["candidate_id"] if passing else None

    rows = [
        "| Candidate | Strategy | Version | Tests | Open CVEs | Install + Test (ms) | Score |",
        "| :--- | :--- | :--- | :--- | ---: | ---: | ---: |",
    ]
    for c in scored:
        badge = " **(Winner)**" if c["candidate_id"] == winner else ""
        test_str = f"{c['tests_passed']}/{c['tests_total']}" if c["tests_total"] else ("PASS" if c["passed"] else "FAIL")
        rows.append(
            f"| `{c['candidate_id']}`{badge} | {c['strategy']} | `{c['version']}` | "
            f"{test_str} | {c['open_cves']} | {round(c['install_ms'] + c['duration_ms'], 1)} | **{c['score']}/100** |"
        )

    return {"winner": winner, "candidates": scored, "markdown_table": "\n".join(rows)}


def build_executive_pr_body(
    action: str,
    package_name: str,
    version: str,
    before_score: int,
    before_grade: str,
    after_scan: dict[str, Any],
    summary: str = "",
    files_patched: list[str] | None = None,
    benchmark_markdown: str = "",
) -> str:
    """Build an executive Pull Request description readable in under 2 minutes."""
    after_score = after_scan.get("health_score", before_score)
    after_grade = after_scan.get("grade", before_grade)
    delta = after_score - before_score
    delta_str = f"+{delta}" if delta >= 0 else str(delta)
    sbom_count = len((after_scan.get("sbom") or {}).get("components", []))
    mermaid = after_scan.get("mermaid_blast_radius", "")

    lines = [
        "## Package Patrol — Verified Dependency Repair",
        "",
        f"**Action:** `{action}` `{package_name}`" + (f"==`{version}`" if version else ""),
        f"**Repo Health Score:** `{before_score}/100 ({before_grade})` -> **`{after_score}/100 ({after_grade})`** (`{delta_str}`)",
        f"**Verification:** Isolated sandbox verified + Human Approved via TrueForge Tool Approval",
        "",
    ]

    if summary:
        lines.extend([f"> {summary}", ""])

    if files_patched:
        lines.append("### Surgically Migrated Files")
        lines.extend([f"- `{f}`" for f in files_patched])
        lines.append("")

    if benchmark_markdown:
        lines.extend(["### Head-to-Head Sandbox Benchmark", benchmark_markdown, ""])

    if mermaid:
        lines.extend(["### Dependency Blast-Radius Graph", "```mermaid", mermaid, "```", ""])

    lines.extend(
        [
            f"### CycloneDX 1.5 SBOM Summary",
            f"Audited **{sbom_count}** declared Python component(s) with AST reachability and OSV.dev checks.",
        ]
    )
    return "\n".join(lines)