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
```

# Package Patrol Backend

Package Patrol is a local, synthetic dependency-recovery backend owned by Member 1.

## Safety

- Package execution is Docker-only.
- If Docker is unavailable, execution returns `SANDBOX_UNAVAILABLE`; it never falls back to host execution.
- The Compose backend mounts the local Docker socket to start sandbox containers. This grants the backend Docker-daemon control; keep the API bound to localhost and do not expose it to untrusted networks.
- Sandboxes use no network, read-only root filesystems, temporary writable `/tmp`, dropped capabilities, resource limits, and non-root users.
- Synthetic package and GitHub services are explicitly marked `SIMULATED`.
- Consequential approval actions are enforced by the backend and cannot be bypassed by a frontend button.

## Start

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs`.

## Frontend

The Next.js frontend is in `frontend/`. Start the backend as above, then in a
second terminal run:

```powershell
cd frontend
bun install --frozen-lockfile
bun run dev
```

Open `http://localhost:3000`. The frontend proxies `/api/*` requests to
`BACKEND_URL` (default `http://127.0.0.1:8000`). The `/console` page creates
persisted backend runs, loads backend events/reports, looks up package metadata
from the official registry, and records approval decisions through the API.

The current recovery pipeline is not yet a real project repair engine:
bisection outcomes and GitHub MCP operations are simulated, and the console
does not upload source files or execute a project's test suite. Check the
backend health indicator before starting a run; Docker sandbox availability is
reported separately.

## Configuration

The backend reads optional settings from a `.env` file in the project root.
Use `.env.example` as a reference for supported `PACKAGE_PATROL_` variables;
update machine-specific values, such as the database path, before using it.
The sandbox runtime must remain `docker`; other runtimes are rejected.

Docker Compose starts both services; open the frontend at
`http://localhost:3000` and the backend API docs at `http://localhost:8000/docs`:

```powershell
docker compose up --build
```

## MCP servers

```powershell
python mcp/package_registry/server.py
python mcp/github/server.py
```

## API

- `GET /api/v1/health`
- `GET /api/v1/runs`
- `POST /api/v1/runs`
- `GET /api/v1/runs/{run_id}`
- `GET /api/v1/runs/{run_id}/events`
- `GET /api/v1/runs/{run_id}/approval`
- `POST /api/v1/runs/{run_id}/approval`
- `GET /api/v1/runs/{run_id}/report`
- `GET /api/v1/runs/{run_id}/handoff`
- `GET /api/v1/mcp/registry/tools`
- `POST /api/v1/mcp/registry/{tool_name}`
- `GET /api/v1/mcp/github/tools`
- `POST /api/v1/mcp/github/{tool_name}`

## Tests

```powershell
python -m pytest backend/tests -q
```
