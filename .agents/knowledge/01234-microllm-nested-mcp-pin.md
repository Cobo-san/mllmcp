---
name: 01234-microllm-nested-mcp-pin
description: >-
  Pinned architecture and scripts for 01234 microllm: dual Motorola Tailscale Termux-API MCP edge servers, llama-server sub-1B Micro-LLM FastMCP workers, Termux:Boot watchdog, and Crostini router.
categories: ["automation", "clusters", "knowledge", "mcp", "models"]
---

# 01234-microllm-nested-mcp-pin

## Saved Pin: `01234 microllm` (Dual Motorola Phones + Crostini Nested Micro-LLM MCP Mesh)

### 1. Mobile MCP Approach Comparison
- **Termux-API**: Low friction (F-Droid `Termux` + `Termux:API`), no root, ideal for battery/Wi-Fi telemetry, clipboard sync, SMS, TTS/STT, notifications, and custom Python/shell scripts. Requires `termux-wake-lock` + battery Unrestricted.
- **ADB**: Full system control (`uiautomator dump`, intents, taps/swipes, logcat), best layered selectively with whitelisted commands.
- **Android Accessibility Service**: Native Kotlin/Java service for always-on low-latency UI tree reading & tapping.

### 2. Sub-1B Inference Engine Selection (`llama-server` vs Ollama vs ONNX Runtime)
- **Winner for Termux 3 GB RAM**: `llama-server` (`llama.cpp`) — ~30–60 MB overhead above GGUF weights, instant `--mmap` cold-start, pinned performance threads (`-t 4`), capped context (`-c 1024`), single slot (`-np 1`), quantized KV cache (`--cache-type-k q8_0 --cache-type-v q8_0`).

### 3. Pinned Ports & Endpoints (Streamable HTTP FastMCP)
- `127.0.0.1:8080/v1/chat/completions` — `llama-server` (`qwen2.5-0.5b-instruct-q4_k_m.gguf`)
- `0.0.0.0:8000/mcp` — `phone_mcp.py` (`Android-Edge-Node` on `XT2271DL` & `XT2615-1`)
- `0.0.0.0:8010/mcp` — `microllm_mcp.py` (`MicroLLM-Workers`: `route_intent`, `condense_notification`, `draft_tool_args`)
- `0.0.0.0:8020/mcp` — `nested_microllm_router_mcp.py` (`Nested-MicroLLM-Synaptic-Router` on Crostini / Cloud)
- `~/.termux/boot/start_edge_ai.sh` — Wake-lock + auto-restart watchdog loops.
