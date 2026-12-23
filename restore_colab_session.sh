#!/usr/bin/env bash
set -euo pipefail
BACKUP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p ~/.gemini/config /content/.agents
cp -f "$BACKUP_DIR/mcp_config.json" ~/.gemini/config/mcp_config.json
cp -f "$BACKUP_DIR/AGENTS.md" /content/AGENTS.md
cp -rf "$BACKUP_DIR/.agents/." /content/.agents/
cp -rf "$BACKUP_DIR/engine/"*.py /content/
echo "Restored Antigravity skills, plugins, containers, mcp_config.json, and Synaptic Matrix engine!"
