# miimpc

Headless Edge-AI node running `llama-server` (Qwen2.5-0.5B-Instruct Q4_K_M) and a stdlib Python JSON-RPC 2.0 MCP bridge on 32-bit `armeabi-v7a` Android Termux.

## Ports
- `8080`: `llama-server` (`127.0.0.1`)
- `8010`: `microllm_mcp.py` (MCP HTTP bridge)
- `8022`: Termux `sshd`

## Quick Start
1. Place `scripts/microllm_mcp.py` in `~/3ai_mcp/` and `scripts/start_edge_ai.sh` in `~/.termux/boot/`.
2. Launch on device: `nohup ~/.termux/boot/start_edge_ai.sh >/dev/null 2>&1 &`
3. Forward from host: `adb -s ZY22HV2F8B forward tcp:8010 tcp:8010`
4. Test: `python3 chromebook/test_mcp.py`
