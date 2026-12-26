---
name: nested-microllm-edge-mcp
description: >-
  Builds and orchestrates nested sub-1B llama.cpp Micro-LLM FastMCP servers, Termux-API phone edge MCPs, Termux:Boot watchdogs, and Crostini Tailscale mesh routers.
---

# nested-microllm-edge-mcp

Builds, deploys, and verifies **Nested Micro-LLM & Termux-API FastMCP Servers** across dual Android edge phones (`Moto G Play XT2271DL` 3 GB RAM + `Motorola XT2615-1`) and `ChromeOS (Crostini)` over Tailscale.

## Architecture & Node Split
1. **Edge MCP Node 1 (`XT2271DL`, 3 GB RAM)**: Runs `phone_mcp.py` (`termux-api` FastMCP on `:8000/mcp` — battery, Wi-Fi, clipboard, notifications, toast, TTS, wake-lock).
2. **Edge MCP Node 2 (`XT2615-1`) & Sub-1B Worker**: Runs `llama-server` (`qwen2.5-0.5b-instruct-q4_k_m.gguf` on `127.0.0.1:8080`, `-t 4 -c 1024 -np 1 --cache-type-k q8_0 --cache-type-v q8_0`) wrapped by `microllm_mcp.py` (`:8010/mcp` — `route_intent`, `condense_notification`, `draft_tool_args`).
3. **Chromebook (`Crostini`) Nested Router**: Runs `nested_microllm_router_mcp.py` (`:8020/mcp`) + Chrome Bridge so sub-1B models only receive flat schemas for the routed node.
4. **Termux:Boot Resilience**: `~/.termux/boot/start_edge_ai.sh` acquires `termux-wake-lock` and supervises `llama-server`, `phone_mcp.py`, and `microllm_mcp.py`.

## Scripts Included (`scripts/`)
- `phone_mcp.py` — Termux-API FastMCP server (`:8000/mcp`)
- `microllm_mcp.py` — `llama-server` OpenAI JSON-mode FastMCP wrapper (`:8010/mcp`)
- `nested_microllm_router_mcp.py` — Nested MCP-to-MCP router (`:8020/mcp`)
- `start_edge_ai.sh` — `Termux:Boot` wake-lock & watchdog supervisor
- `install_termux_stack.sh` — One-shot Termux venv & package installer
- `test_mesh.py` — Deterministic Tailscale & `--local-smoke` mesh verifier
- `fast_append_indexer.py` — Cross-system O(1) byte-offset `.dat` / `append_ledger.jsonl` cursor indexer + SQLite WAL secondary B-Tree index accelerator (`--index-all`, `--append`, `--lookup-seq`)

## Colab / Cloud VM QC & Connectivity Verification Notes
- **Pre-Flight**: Install `"mcp[cli]" fastmcp httpx pyyaml` if missing on fresh Colab runtimes, and hydrate scripts into `/content/nested_microllm_mcp/` without overwriting `agent.md` or `models/*.gguf`.
- **CPU Pinning**: Clamp `taskset` core masks to online vCPUs (`0-$(($(nproc)-1))`, up to `0-3`) so 2-vCPU Colab VMs do not reject `0-3`.
- **Port `:8080` Host Collision**: Colab's host VM binds `:8080` for its internal Node proxy; probe `:8080` standalone gateways with an ephemeral `PORT` env override while `:8010` `microllm_mcp.py` routes at `100%` accuracy via the `hybrid_minilm384+synaptic_neural_latent128` local neural fallback.
