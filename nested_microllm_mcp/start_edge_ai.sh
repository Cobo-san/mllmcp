#!/data/data/com.termux/files/usr/bin/bash
# Termux:Boot Auto-Start & Watchdog Script (~/.termux/boot/start_edge_ai.sh)
# Acquires Android wake-lock, keeps llama-server pinned on 127.0.0.1:8080,
# runs phone_mcp.py on 0.0.0.0:8000, and runs microllm_mcp.py on 0.0.0.0:8010.
# Set ENABLE_LLAMA=0 on 3 GB edge-only phones (e.g. Moto G Play XT2271DL) if running tool-only mode.

if command -v termux-wake-lock >/dev/null 2>&1; then
  termux-wake-lock
fi

export HOME="${HOME:-/data/data/com.termux/files/home}"
export ENABLE_LLAMA="${ENABLE_LLAMA:-1}"
export ENABLE_PHONE_MCP="${ENABLE_PHONE_MCP:-1}"
export ENABLE_MICROLLM_MCP="${ENABLE_MICROLLM_MCP:-1}"

MODEL="${MICROLLM_GGUF_PATH:-$HOME/models/qwen2.5-0.5b-instruct-q4_k_m.gguf}"
MCP_DIR="$HOME/3ai_mcp"
LOG_DIR="$MCP_DIR/logs"
mkdir -p "$LOG_DIR"
[ -f "$MCP_DIR/fast_append_indexer.py" ] && python "$MCP_DIR/fast_append_indexer.py" --append --event-type termux_boot_start --component start_edge_ai --summary "Booted Termux edge AI watchdogs" >> "$LOG_DIR/append_index.log" 2>&1 || true

# 1. Start llama-server watchdog on localhost:8080 (mmap, 4 perf threads, 1024 ctx, q8_0 KV cache)
if [ "$ENABLE_LLAMA" = "1" ]; then
  (
    while true; do
      if ! pgrep -f "llama-server" >/dev/null 2>&1; then
        echo "[$(date)] Starting llama-server ($MODEL)..." >> "$LOG_DIR/llama.log"
        llama-server \
          -m "$MODEL" \
          --host 127.0.0.1 --port 8080 \
          -t 4 -c 1024 -np 1 \
          --cache-type-k q8_0 --cache-type-v q8_0 \
          >> "$LOG_DIR/llama.log" 2>&1
      fi
      sleep 10
    done
  ) &
fi

# 2. Start Termux-API Phone Edge FastMCP watchdog on 0.0.0.0:8000
if [ "$ENABLE_PHONE_MCP" = "1" ]; then
  (
    [ -f "$MCP_DIR/bin/activate" ] && source "$MCP_DIR/bin/activate"
    while true; do
      if ! pgrep -f "phone_mcp.py" >/dev/null 2>&1; then
        echo "[$(date)] Starting phone_mcp.py on :8000..." >> "$LOG_DIR/phone_mcp.log"
        MCP_PORT=8000 MCP_TRANSPORT=http python "$MCP_DIR/phone_mcp.py" >> "$LOG_DIR/phone_mcp.log" 2>&1
      fi
      sleep 10
    done
  ) &
fi

# 3. Start Micro-LLM FastMCP worker watchdog on 0.0.0.0:8010
if [ "$ENABLE_MICROLLM_MCP" = "1" ]; then
  (
    [ -f "$MCP_DIR/bin/activate" ] && source "$MCP_DIR/bin/activate"
    while true; do
      if ! pgrep -f "microllm_mcp.py" >/dev/null 2>&1; then
        echo "[$(date)] Starting microllm_mcp.py on :8010..." >> "$LOG_DIR/microllm_mcp.log"
        MCP_PORT=8010 MCP_TRANSPORT=http python "$MCP_DIR/microllm_mcp.py" >> "$LOG_DIR/microllm_mcp.log" 2>&1
      fi
      sleep 10
    done
  ) &
fi
