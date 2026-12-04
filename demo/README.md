# Package Patrol — Synthetic Demo Lab

100% synthetic Python assets for demonstrating Package Patrol safely.

## Assets
- `packages/textutils-1.0.0`: Working version (`clean_text`).
- `packages/textutils-2.0.0`: Breaking upgrade (`clean_text` renamed to `normalize_text`).
- `packages/fastformat-1.0.0`: Harmless suspicious package (reads fake `.env.canary` on import).
- `packages/unusedhelper-1.0.0`: Unused dependency for Failure Drill #2.
- `demo_app/`: Small Python project with unit tests and `golden_outputs.json`.
- `.env.canary`: Fake bait credentials only.

## Reproduce Working vs. Broken Build
1. Install working v1: `pip install --no-build-isolation ./demo/packages/textutils-1.0.0 ./demo/packages/unusedhelper-1.0.0`
2. Run tests (PASS): `pytest demo/demo_app/tests`
3. Upgrade to v2: `pip install --no-build-isolation --force-reinstall ./demo/packages/textutils-2.0.0`
4. Run tests (FAIL with ImportError): `pytest demo/demo_app/tests`