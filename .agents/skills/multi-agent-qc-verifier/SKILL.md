---
name: multi-agent-qc-verifier
description: >-
  Ingests hand-off manifests (agent.md) and executes end-to-end SQLite/DuckDB schema parity, GGUF/Compose checks, and live FastMCP/HTTP + cluster dispatch connectivity verification across all 39 registered entities.
---

# multi-agent-qc-verifier

Executes complete Quality Control (QC) ingestion, schema validation, DuckDB/SQLite parity self-healing, and live FastMCP/HTTP + cluster dispatch verification across all **39 registered Synaptic entities** (`19` standalone `agent_containers` + `20` `agent_cluster_containers`) defined in `/content/nested_microllm_mcp/agent.md`.

## Execution Steps
1. **Hydrate Pre-Flight**: Ensure `"mcp[cli]" fastmcp httpx pyyaml` are installed and `/content/nested_microllm_mcp/` scripts are hydrated.
2. **Schema, GGUF, Compose & Parquet Parity Check**:
   ```bash
   python3 /content/.agents/skills/multi-agent-qc-verifier/scripts/validate_39_entities.py
   ```
   Validates `agent.md` frontmatter, GGUF v3 header (`qwen2.5-0.5b-instruct-q4_k_m.gguf`), Cloud VM `docker-compose.yml` (`:8080`, `:8000`, `:8010`, `:8020`, `--mlock`), SQLite WAL (`timeout=30.0`), DuckDB Parquet row/ID parity, and 5-file container bundle completeness.
3. **Live Connectivity & 20-Cluster Dispatch Check**:
   ```bash
   python3 /content/.agents/skills/multi-agent-qc-verifier/scripts/verify_39_connectivity.py
   ```
   Spins up `:8000/mcp` (`phone_mcp.py`), `:8010/mcp` (`microllm_mcp.py`), and `:8020/mcp` (`nested_microllm_router_mcp.py`) with clamped `taskset` CPU pinning, probes all 16 standalone HTTP JSON agent gateways (using ephemeral `PORT` override if Colab binds `:8080`), and executes live `dispatch_cluster_task` probes across all 20 multi-agent clusters.
4. **Persist & Lock**: Run the `synaptic-automation-commands` persist chain (`finalize_notebook_and_checkpoint.py` -> `package_usb_portable_vault.py` -> `run_codespaces_smoke_test.sh` -> `lock_verified_readonly.py --lock && --verify`).
