# Copilot CLI Instructions — ItsaFugazi/mllmcp (`~/miimpc`)

## Environment
- Host: ChromeOS Crostini (`penguin`). Keep overhead minimal; avoid spawning local `npx`/Docker MCP servers.
- Workspace: `~/miimpc`
- Python venv: `~/miimpc/.venv` (`source .venv/bin/activate` or run `~/miimpc/.venv/bin/python3`).
- Core runtime dependencies: `fastmcp`, `httpx`, `starlette`, `pytest`.

## Nested FastMCP Mesh
- **Phone MCP**: port `8000` (7 tools)
- **Micro-LLM Worker** (`nested_microllm_mcp/microllm_mcp.py`): port `8010`
  - FastMCP endpoint: `http://127.0.0.1:8010/mcp`
  - Tools: `route_intent`, `condense_notification`, `draft_tool_args`, `worker_health`
  - Legacy compatibility endpoint: `GET http://127.0.0.1:8010/health` (returns HTTP 200 JSON)
  - Offline behavior: when `llama-server` on port `8080` / mobile node is unreachable, run locally with deterministic fallback enabled.
- **Nested Router**: port `8020` (5 tools)

## Configured Copilot MCP Servers (`~/.copilot/mcp-config.json`)
- Built-in: `github-mcp-server`
- Remote HTTP: `context7`, `microsoftLearn`, `geminiDocs`, `colab`
- Template snapshot saved in repo at `config/mcp-config.template.json`.

## Verification Commands
- Syntax check: `~/miimpc/.venv/bin/python3 -m py_compile nested_microllm_mcp/microllm_mcp.py chromebook/test_mcp.py`
- Health probe: `curl -sf http://127.0.0.1:8010/health`
- Chromebook MCP test: `~/miimpc/.venv/bin/python3 chromebook/test_mcp.py`
- Bounded pytest check: `timeout 20s ~/miimpc/.venv/bin/python3 -m pytest --collect-only -q`

## Working Rules
- Preserve existing `/mcp` tool contracts on port `8010`; do not replace the nested worker with the legacy bridge.
- Never commit `.venv/`, `__pycache__/`, `*.bak.*`, logs, or credentials.
- Repository remote: `https://github.com/ItsaFugazi/mllmcp.git`
