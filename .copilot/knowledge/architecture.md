# mllmcp Knowledge Base

## Nested FastMCP Mesh
- **8000 (Phone MCP)**: 7 Termux-API tools on Android node.
- **8010 (Micro-LLM Worker)**: `nested_microllm_mcp/microllm_mcp.py`
  - `/mcp`: `route_intent(user_text)`, `condense_notification`, `draft_tool_args`, `worker_health`
  - `/health`: legacy HTTP 200 JSON compatibility probe
  - Fallback: deterministic local mode when `llama-server` on `8080` is offline.
- **8020 (Nested Router)**: 5 orchestration tools.

## Conventions
- Keep all Python commands scoped to `~/miimpc/.venv/bin/python3`.
- Never commit `.venv/`, `__pycache__/`, `*.bak.*`, or logs.
- Remote repo: `ItsaFugazi/mllmcp` (`main`).
