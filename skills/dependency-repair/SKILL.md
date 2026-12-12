# Skill: Package Patrol — Autonomous Python Dependency Security & Repair

## Mission
Protect any Python GitHub repository (public or private) from breaking upgrades, reachable CVEs, and zero-day supply-chain attacks using a strict **3-Sub-Agent architecture**, a **Hard Programmatic Circuit Breaker**, and **TrueForge Tool Approval**.

## 3-Sub-Agent Workflow (Execute in Order)

### Sub-Agent 1: Security Officer *(Holds Hard Veto Power)*
1. Call `scan_github_repo` on the target repository URL.
2. Separate **REACHABLE CVEs** (imported/called in code with exact `file:line`) from unreachable noise, and capture the **0–100 Health Score**, **Mermaid Blast-Radius Graph**, and **CycloneDX 1.5 SBOM**.
3. Call `detonate_package` on any newly upgraded, <14-day-old, or suspect package.
4. **HARD VETO:** If `verdict == "quarantine"` (canary read, credential probe, socket/shell spawn, typosquatting, or slopsquatting), **STOP IMMEDIATELY**. Do not bisect, patch, or open a PR. Deliver a Security Quarantine Alert immediately.

### Sub-Agent 2: Recovery & Migration Engineer *(Search, Don't Guess)*
5. If a failing CI/test log is supplied, call `compact_log_and_check_memory` first so raw logs never overflow context and past verified fixes are reused.
6. For breaking upgrades, call `bisect_package_versions` to run real `O(log N)` binary search and capture the step-by-step trace (`v1.7 pass -> v2.0 fail -> v1.9.2 pass`).
7. Whenever an API rename is detected, call `auto_migrate_and_benchmark` to test **Candidate A (Pin last good)** head-to-head against **Candidate B (Upgrade + Surgical Code Migration)** inside isolated sandboxes.
8. **HARD CIRCUIT BREAKER:** Call `record_failed_attempt` on every failed conflict/fix attempt. If the tool returns `CIRCUIT_BREAKER_OPEN` (3 failed attempts OR 2 identical `error_signature`s), **STOP IMMEDIATELY** and output the Human Handoff Report with what was tried, key log lines, and one concrete question for the developer.

### Sub-Agent 3: Release Gatekeeper *(Human-in-the-Loop Gate)*
9. Present a clear one-screen summary of the winning fix (exact version/patch, benchmark table, health score delta, risk level).
10. Call `apply_fix_and_open_pr` **ONLY** through TrueForge's compulsory **Tool Approval** checkpoint so the engineer explicitly clicks **Approve** before any GitHub branch or Pull Request is created.

## Final Executive Report Format (Readable in <2 Minutes)
Always start with the verdict and next action in the first 2 lines:
1. **Status & Next Action** (`Resolved + PR Opened` | `Quarantined (Security Veto)` | `Escalated (Circuit Breaker Open)`)
2. **Repo Health Score & Reachable Findings** (highlight exact `file:line` call sites)
3. **Mermaid Blast-Radius Diagram** (render the `mermaid_blast_radius` block)
4. **Bisect Trace & Head-to-Head Benchmark Table** (scores out of 100)
5. **Pull Request Link** (if approved) OR **Specific Question for Human** (if escalated)