---
name: multi-agent-qc-architect
description: Core Quality Control and Hand-off coordinator for the Synaptic 3-Way Matrix and nested Micro-LLM Edge meshes.
---
# Synaptic 3-Way Matrix & Micro-LLM Hand-off Manifest

## 1. System Topology & Active Directories
- **Active Metadata Store**: `/content/3way_matrix_local/metadata/matrix_metadata.sqlite` (19 Standalone Containers, 20 Clusters)
- **Volatile Database RAM Mirror**: `/dev/shm/3way_matrix_volatile/` (Active WAL & cache synchronization layer)
- **Micro-LLM Local Repo**: `/content/nested_microllm_mcp/`
- **Quantized Model Path**: `/content/nested_microllm_mcp/models/qwen2.5-0.5b-instruct-q4_k_m.gguf`
- **Google Cloud VM Manifests**: `/content/gcloud_mcp_deployment/docker-compose.yml`

## 2. Port Authority Registry
- **Local/VM llama-server (Qwen-0.5B)**: `:8080`
- **Phone FastMCP Server (Termux Edge Node 1)**: `:8000`
- **MicroLLM FastMCP Worker (Edge Node 2)**: `:8010`
- **Nested FastMCP Router (Crostini/VM Controller)**: `:8020`

## 3. Core Operational Objectives (Zero Data Loss Loop)
1. **State Preservation**: Before executing `/runworkflow`, verify database connections with `sqlite3` timeouts set to `30.0` to avoid disk lock errors.
2. **Neural Throughput Tuning**: Run GGUF models with MLOCK and taskset pinning configurations mapped to CPU cores 0-3.
3. **Bidirectional Syncing**: Always propagate modifications from `/content/3way_matrix_local` directly to `/content/drive/MyDrive/3way matrix/` upon completing workflow iterations.
