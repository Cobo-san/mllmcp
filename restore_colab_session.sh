#!/usr/bin/env bash
set -euo pipefail
BACKUP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p ~/.gemini/config /content/.agents /content/nested_microllm_mcp
[ -f "$BACKUP_DIR/mcp_config.json" ] && cp -f "$BACKUP_DIR/mcp_config.json" ~/.gemini/config/mcp_config.json
[ -f "$BACKUP_DIR/AGENTS.md" ] && cp -f "$BACKUP_DIR/AGENTS.md" /content/AGENTS.md
[ -d "$BACKUP_DIR/.agents" ] && cp -rf "$BACKUP_DIR/.agents/." /content/.agents/
if compgen -G "$BACKUP_DIR/engine/*.py" > /dev/null; then
  cp -rf "$BACKUP_DIR/engine/"*.py /content/
fi
if [ -d "$BACKUP_DIR/nested_microllm_mcp" ]; then
  cp -rf "$BACKUP_DIR/nested_microllm_mcp/." /content/nested_microllm_mcp/
  chmod +x /content/nested_microllm_mcp/*.py /content/nested_microllm_mcp/*.sh 2>/dev/null || true
fi
echo "Restored Antigravity skills, plugins, containers, nested_microllm_mcp, mcp_config.json, and Synaptic Matrix engine!"
