#!/usr/bin/env bash
set -euo pipefail
cd "$HOME/miimpc"
echo "==> Running mllmcp Copilot startup checks..."
.venv/bin/python3 -m py_compile nested_microllm_mcp/microllm_mcp.py chromebook/test_mcp.py
if curl -sf http://127.0.0.1:8010/health >/dev/null 2>&1; then
  echo "Worker 8010: ONLINE"
  .venv/bin/python3 chromebook/test_mcp.py
else
  echo "Worker 8010: OFFLINE (start detached with: nohup .venv/bin/python3 nested_microllm_mcp/microllm_mcp.py </dev/null > microllm_worker.log 2>&1 &)"
fi
timeout 20s .venv/bin/python3 -m pytest --collect-only -q || true
