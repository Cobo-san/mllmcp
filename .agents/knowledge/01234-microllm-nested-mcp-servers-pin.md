---
memory_id: 01234-microllm-nested-mcp-servers-pin
title: "01234 MicroLLM \u2014 Nested Sub-1B llama.cpp & Termux-API FastMCP Mesh"
updated_at: 2026-12-26T05:04:23Z
tags: ["01234-microllm", "fastmcp", "termux-api", "llama-cpp", "tailscale", "crostini", "sub-1b"]
---

# 01234 MicroLLM — Nested Sub-1B llama.cpp & Termux-API FastMCP Mesh

## Pinned Nested Micro-LLM FastMCP Stack (`01234 microllm`)
- **Scripts Directory**: `/content/nested_microllm_mcp/` (mirrored to `.agents/skills/nested-microllm-edge-mcp/scripts/`, `agy_github_backup_repo/nested_microllm_mcp/`, and Google Drive `3way matrix`).
- **Edge MCP Node 1 (`Moto G Play XT2271DL`, 3 GB RAM)**: Stateless `phone_mcp.py` (`:8000/mcp` Streamable HTTP; 0 MB model weights).
- **Edge MCP Node 2 (`Motorola XT2615-1`) & Sub-1B Worker**: `llama-server` (`qwen2.5-0.5b-instruct-q4_k_m.gguf` on `127.0.0.1:8080`, `-t 4 -c 1024 -np 1 --cache-type-k q8_0 --cache-type-v q8_0`) wrapped by `microllm_mcp.py` (`:8010/mcp` — `route_intent`, `condense_notification`, `draft_tool_args`).
- **Crostini Nested Router**: `nested_microllm_router_mcp.py` (`:8020/mcp`) classifies intent first via `microllm_mcp` and invokes only the single target MCP node to prevent sub-1B schema bloat.
- **Termux:Boot Watchdog**: `start_edge_ai.sh` (`termux-wake-lock` + 10s restart loops) & `install_termux_stack.sh`.
- **Quantized Sub-1B Guidance**: Customize quantized MCP server wrappers (`llama-server` + `q8_0` KV cache + `Q4_K_M`/`Q5_K_M` off-the-shelf 0.5B–0.8B GGUF now), then QLoRA fine-tune on 3-Way Matrix SFT logs later.
