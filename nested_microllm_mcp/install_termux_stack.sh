#!/usr/bin/env bash
# Automated Termux Installer for Nested Micro-LLM & Phone Edge FastMCP Stack
# Target devices: Moto G Play XT2271DL (3GB RAM) & Motorola XT2615-1
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST_DIR="${HOME}/3ai_mcp"
BOOT_DIR="${HOME}/.termux/boot"

echo "[1/4] Ensuring directories exist at ${DEST_DIR} and ${BOOT_DIR}..."
mkdir -p "${DEST_DIR}/logs" "${BOOT_DIR}" "${HOME}/models"

if command -v pkg >/dev/null 2>&1; then
  echo "[2/4] Installing Termux packages (python, termux-api, llama-cpp)..."
  pkg update -y
  pkg install -y python termux-api
  pkg install -y llama-cpp || echo "Note: llama-cpp optional on 3GB edge-only node."
fi

if [ ! -d "${DEST_DIR}/bin" ]; then
  echo "[3/4] Creating Python virtualenv in ${DEST_DIR}..."
  python3 -m venv "${DEST_DIR}"
fi

# shellcheck disable=SC1091
source "${DEST_DIR}/bin/activate"
pip install --upgrade pip
pip install "mcp[cli]" fastmcp httpx

echo "[4/4] Copying FastMCP servers and Termux:Boot watchdog..."
cp -f "${SCRIPT_DIR}/phone_mcp.py" "${DEST_DIR}/phone_mcp.py"
cp -f "${SCRIPT_DIR}/microllm_mcp.py" "${DEST_DIR}/microllm_mcp.py"
cp -f "${SCRIPT_DIR}/nested_microllm_router_mcp.py" "${DEST_DIR}/nested_microllm_router_mcp.py"
[ -f "${SCRIPT_DIR}/fast_append_indexer.py" ] && cp -f "${SCRIPT_DIR}/fast_append_indexer.py" "${DEST_DIR}/fast_append_indexer.py"
cp -f "${SCRIPT_DIR}/start_edge_ai.sh" "${BOOT_DIR}/start_edge_ai.sh"
chmod +x "${DEST_DIR}"/*.py "${BOOT_DIR}/start_edge_ai.sh"
python3 "${DEST_DIR}/fast_append_indexer.py" --index-all >/dev/null 2>&1 || true

echo "Done! Exempt Termux, Termux:API, Termux:Boot, and Tailscale from Android battery optimization."
