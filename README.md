# Package Patrol Backend

Package Patrol is a local, synthetic dependency-recovery backend owned by Member 1.

## Safety

- Package execution is Docker-only.
- If Docker is unavailable, execution returns `SANDBOX_UNAVAILABLE`; it never falls back to host execution.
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

## Configuration

The backend reads optional settings from a `.env` file in the project root.
Use `.env.example` as a reference for supported `PACKAGE_PATROL_` variables;
update machine-specific values, such as the database path, before using it.
The sandbox runtime must remain `docker`; other runtimes are rejected.

Docker compose:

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
