# Package Patrol — TrueForge MCP Server & 3-Sub-Agent Skill

Autonomous Python dependency repair & supply-chain security system built on **TrueForge** for Code Relay 5.0.

## Key Capabilities (6/6 TrueForge Rubric Coverage)
- **AST CVE Reachability & Mermaid Blast-Radius:** Separates reachable CVEs (`file:line`) from noise and generates a live visual dependency graph + CycloneDX 1.5 SBOM.
- **Deep Behavioral Detonation (Security Veto):** Uses Python `sys.addaudithook` + static AST analysis to catch `.env.canary` reads, credential probes, outbound sockets, shell spawns, typosquatting, and <14-day slopsquatted packages.
- **Real `O(log N)` Binary-Search Bisect & Dual-Strategy Auto-Migration:** Benchmarks **Pin old** vs. **Forward Upgrade + Surgical AST Code Patch** head-to-head out of 100.
- **Hard Programmatic Circuit Breaker:** Tool-boundary stop rule locks retries at 3 failed attempts or 2 identical `error_signature`s and forces a clean human handoff.
- **Compulsory Human Approval & Executive PRs:** Every repository write pauses at TrueForge **Tool Approval** before opening a real GitHub PR with the Health Score delta, Mermaid graph, Benchmark Table, and SBOM.

## Quickstart (2 Terminals)

### Terminal 1 — Start Package Patrol MCP Server
```bash
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python mcp_server.py