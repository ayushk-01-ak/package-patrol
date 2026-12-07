# Package Patrol (TrueForge MCP Server + Skill)

Automated Python dependency repair and supply-chain security agent built on **TrueForge** for Code Relay 5.0.

## Quickstart (2 Terminals)

### Terminal 1 — Start Package Patrol MCP Server
```bash
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python mcp_server.py