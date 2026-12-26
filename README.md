# Synaptic 3-Way Matrix — Complete Models, Agents & Clusters Container Fleet

Complete containerized runtime fleet extracted and rebuilt from Google Drive vaults (`QENTA-PRIME`, `Living Repository / Cobo-San`, `UAO Quad-Model Router`, `HyperV_Architect`, `Sovereign AI Kernel`, `AlmaLinux/Ubuntu/FreeBSD`, `Microsoft Foundry`, and `Gemini 4 / Antigravity`).

## Fleet Totals
- **22 Model Containers** (`.agents/containers/models/` — Cloud Gemini 4 + Hybrid Embeddings + PyTorch Self-Healing Net + Local GGUF Llama-3.3-70B, Qwen-2.5-32B/7B, DeepSeek-R1-70B, Codestral-22B, Gemma-4-31B, Gemma-3-4B, Whisper+Piper, LLaVA+Qwen2-VL, FLUX+MusicGen, AVX2 SIMD, Intel oneMKL)
- **15 Standalone Agent Containers** (`.agents/containers/agents/` — Consensus Verifier, QENTA 23-Qubit Captain, DDH Vault Lock, Embedded Tracer, Custom Grant Bots, Dynamic Quad Router, Master Assembly + Tri-Mirror + RAG Agents, Synaptic Architect)
- **14 Multi-Agent Cluster Compose Stacks** (`.agents/containers/clusters/` — 13 full multi-container topologies)

## GitHub Codespaces & Docker Quickstart
```bash
# 1. Validate & build all 33 model + agent Docker images (uses lightweight Codespaces-ready Dockerfiles by default)
./scripts/build_all_containers.sh

# 2. Launch only standalone agents, cloud models, local models, or the entire fleet via Docker Compose profiles
./scripts/build_all_containers.sh --up agents
./scripts/build_all_containers.sh --up cloud-models
./scripts/build_all_containers.sh --up all

# 3. Launch any specific multi-agent cluster topology
./scripts/build_all_containers.sh --cluster cluster-rebuilt-cobo-7microservice-golden-stack

# 4. Production GPU build (CUDA llama.cpp / vLLM base images) & push to GHCR
./scripts/build_all_containers.sh --gpu --push
```

## Repository Manifests & Metadata
- `docker-compose.yml` — Unified multi-profile Docker Compose file for all 33 model & standalone agent containers
- `containers-catalog.yaml` — Master YAML inventory of all models, agents, and clusters
- `k8s/synaptic-containers-fleet.yaml` — Kubernetes `Namespace`, `Deployment`, and `Service` manifests
- `scripts/build_all_containers.sh` — Universal Docker build, validation, GHCR push, and Compose launcher script
- `.devcontainer/devcontainer.json` & `.devcontainer/codespaces_metadata.json` — GitHub Codespaces DinD environment, auto-forwarded ports, secrets declarations, and machine-readable fleet metadata
- `memory/*.md`, `metadata/*.json`, `logs/synaptic_save_ledger.dat` — Persistent Markdown memories, JSON metadata, and hash-chained append-only `.dat` save log
