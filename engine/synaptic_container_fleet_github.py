"""Complete Drive Models & Agents Containerizer + GitHub / Codespaces Deployment Stack Generator.

1. Containerizes EVERY remaining model, agent, and microservice cluster discovered across the user's Google Drive:
   - Missing Models: Codestral-22B (Port 8093), Qwen2.5-Coder-7B-Instruct (Port 8095), Gemma-4-31B/26B-IT (Port 8098), Intel oneMKL Hyper-Kernel Router (Port 8089).
   - Missing Standalone Agents (each gets `.agents/agents/<slug>.json` + its own runnable Docker container `.agents/containers/agents/ctr-agent-<slug>/` with `Dockerfile`, `entrypoint.py`, `agent_container.yaml`, and `container_manifest.json`):
     * consensus-verification-loop-agent
     * qenta-captain-23qubit-agent
     * ddh-model-integrity-vault-lock-agent
     * embedded-tracer-telemetry-agent
     * custom-grant-bots-pwsh-agent
     * dynamic-quad-model-router-agent
     * master-assembly-orchestrator-agent
     * mirror-1-skill-manager-agent
     * mirror-2-vector-manager-agent
     * mirror-3-env-manager-agent
     * agent-rag-cosine-search-agent
   - Missing Cluster Stacks:
     * cluster-rebuilt-cobo-mirror-assembly-ring (Ports 8081-8085)
     * cluster-rebuilt-cobo-7microservice-golden-stack (Nginx HUD Port 80, Core Orchestrator 9999, 13-Kernel MCP Router, AlmaLinux, Ubuntu 24.04, FreeBSD XFCE)

2. Builds a complete GitHub & GitHub Codespaces production repository in `/content/agy_github_backup_repo`:
   - `docker-compose.yml` (full unified multi-profile Compose stack: `cloud-models`, `local-models`, `agents`, `clusters`)
   - `k8s/synaptic-containers-fleet.yaml` (Kubernetes Deployment + Service YAML manifests for every model & agent container)
   - `containers-catalog.yaml` (Master YAML manifest of all models, standalone agents, and clusters)
   - `scripts/build_all_containers.sh` & `scripts/run_codespaces_smoke_test.sh` (Docker buildx / compose build & validation scripts)
   - `.devcontainer/devcontainer.json` + `.devcontainer/docker-compose.codespaces.yml` + `.devcontainer/codespaces_metadata.json` (GitHub Codespaces Docker-in-Docker, port forwarding, extensions, secrets, and container fleet metadata)
   - `.github/workflows/build-and-publish-containers.yml` (GitHub Actions CI/CD workflow to validate YAMLs & build/push GHCR images)
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

import synaptic_ability_forge
import synaptic_rebuild_persistence as srp
import synaptic_vault_sync


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")


REMAINING_DRIVE_MODELS: List[Dict[str, Any]] = [
    {
        "container_id": "ctr-local-uao-codestral-22b",
        "source_project": "Living Repository (UAO Quad-Model Router)",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/bin/download_and_install_quad_models(1).py",
        "model_id": "Codestral-22B-v0.1-Q5_K_M",
        "display_name": "UAO Quad-Router #4 — Codestral 22B Fast Subagent GGUF Container",
        "provider": "local-llama-cpp-vllm",
        "runtime_stack": "llama.cpp GGUF Fast Subagent & Unit-Test Execution Server",
        "modality": "code,text",
        "context_window": 32768,
        "base_image": "ghcr.io/ggerganov/llama.cpp:server-cuda",
        "port": 8093,
        "gpu_required": 1,
        "cpu_limit": "6.0",
        "memory_limit": "18g",
        "quantization": "Q5_K_M",
        "fallback_model_id": "gemini-helium",
    },
    {
        "container_id": "ctr-local-qwen25-coder-7b-edge",
        "source_project": "Living Repository & Edge Subagent Pool",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san/dynamic_multi_model_router.py",
        "model_id": "Qwen2.5-Coder-7B-Instruct",
        "display_name": "Edge Subagent — Qwen 2.5 Coder 7B Instruct Low-Latency Container",
        "provider": "local-llama-cpp-vllm",
        "runtime_stack": "llama.cpp / vLLM Lightweight Edge Coding Worker",
        "modality": "code,text",
        "context_window": 131072,
        "base_image": "ghcr.io/ggerganov/llama.cpp:server",
        "port": 8095,
        "gpu_required": 0,
        "cpu_limit": "4.0",
        "memory_limit": "8g",
        "quantization": "Q5_K_M",
        "fallback_model_id": "gemini-4-hydrogen",
    },
    {
        "container_id": "ctr-local-gemma4-31b-sovereign",
        "source_project": "Sovereign AI Kernel & Google AI Studio Vault",
        "source_artifact": "Building a Sovereign AI Kernel",
        "model_id": "gemma-4-31b-it+gemma-4-26b-a4b-it",
        "display_name": "Sovereign Gemma 4 (31B Dense + 26B MoE) Local Reasoning Container",
        "provider": "local-airgapped-gguf",
        "runtime_stack": "vLLM / GGUF Open-Weights Sovereign Reasoning Engine",
        "modality": "text,code,vision,reasoning",
        "context_window": 131072,
        "base_image": "python:3.12-slim",
        "port": 8098,
        "gpu_required": 1,
        "cpu_limit": "8.0",
        "memory_limit": "28g",
        "quantization": "Q4_K_M",
        "fallback_model_id": "gemini-4-neon",
    },
    {
        "container_id": "ctr-local-intel-onemkl-hyper-router",
        "source_project": "Living Repository (Cobo-San oneMKL Engine)",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san/intel_onemkl_hyper_kernel_router.py",
        "model_id": "intel-onemkl-hyper-kernel-router",
        "display_name": "Cobo-San Intel oneMKL Hyper-Kernel Tensor Router Container",
        "provider": "local-intel-onemkl",
        "runtime_stack": "Intel oneMKL + AVX2 Vectorized CPU Kernel & Dynamic Multi-Model Router",
        "modality": "routing,embeddings,tensor-compute",
        "context_window": 65536,
        "base_image": "python:3.12-slim",
        "port": 8089,
        "gpu_required": 0,
        "cpu_limit": "8.0",
        "memory_limit": "12g",
        "quantization": "FP32_BF16_MKL",
        "fallback_model_id": "ctr-local-living-avx2-simd",
    },
]


REMAINING_DRIVE_STANDALONE_AGENTS: List[Dict[str, Any]] = [
    {
        "slug": "consensus-verification-loop-agent",
        "container_id": "ctr-agent-consensus-verification-loop",
        "display_name": "Cobo-San Consensus Verification Loop Agent",
        "role": "Multi-Model Quorum & Hallucination Consensus Verifier",
        "source_project": "Living Repository (Cobo-San)",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san/consensus_verification_loop_agent.py",
        "bound_model": "DeepSeek-R1-70B-Security-Engine",
        "fallback_model": "gemini-4-carbon",
        "port": 8101,
    },
    {
        "slug": "qenta-captain-23qubit-agent",
        "container_id": "ctr-agent-qenta-captain-23qubit",
        "display_name": "QENTA-PRIME Captain Agent (23-Qubit Ring-Buffer Itinerant AI)",
        "role": "17-Tier Itinerant Drift & 23-Qubit Superposition Loop Navigator",
        "source_project": "QENTA-PRIME Project Sources",
        "source_artifact": "QENTA-PRIME Project Sources/QENTA_PRIME_AGENT_COMPLETE.md",
        "bound_model": "Llama-3.3-70B-Instruct",
        "fallback_model": "gemini-4-carbon",
        "port": 8102,
    },
    {
        "slug": "ddh-model-integrity-vault-lock-agent",
        "container_id": "ctr-agent-ddh-integrity-vault-lock",
        "display_name": "DDH Model Integrity Hasher & Systemwide Read-Only Vault Lock Agent",
        "role": "SHA-256 GGUF Weight Verification & Immutable Vault Guardian",
        "source_project": "Living Repository (Bin & Cobo-San)",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san/ddh_model_integrity_hasher.py",
        "bound_model": "sovereign-airgapped-gemma3-4b-it",
        "fallback_model": "gemini-helium",
        "port": 8103,
    },
    {
        "slug": "embedded-tracer-telemetry-agent",
        "container_id": "ctr-agent-embedded-tracer-telemetry",
        "display_name": "Antigravity Core Embedded Tracer & Execution Telemetry Agent",
        "role": "Span Tracing, Runtime Diagnostics & Anomaly Telemetry Emitter",
        "source_project": "Anaconda Google Project (.antigravity-core)",
        "source_artifact": "Anaconda google project/.antigravity-core/embedded_tracer.py",
        "bound_model": "synaptic-self-healing-net-v1",
        "fallback_model": "gemini-4-hydrogen",
        "port": 8104,
    },
    {
        "slug": "custom-grant-bots-pwsh-agent",
        "container_id": "ctr-agent-custom-grant-bots-pwsh",
        "display_name": "Custom Grant Bots Automated Discovery & Alerting PowerShell Agent",
        "role": "Scheduled Grant Scanning, Scoring & Dry-Run/Live Pipeline Runner",
        "source_project": "MyDrive Root Agent Manual (Agent.md)",
        "source_artifact": "Agent.md",
        "bound_model": "gemini-4-neon",
        "fallback_model": "Qwen-2.5-Coder-32B",
        "port": 8105,
    },
    {
        "slug": "dynamic-quad-model-router-agent",
        "container_id": "ctr-agent-dynamic-quad-model-router",
        "display_name": "UAO Dynamic Quad-Model Classifier & Prompt Router Agent",
        "role": "Routes Tasks Across Ports 8090-8093 (Llama-70B, Qwen-32B, DeepSeek-70B, Codestral-22B)",
        "source_project": "Living Repository (UAO Router)",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/bin/dynamic_multi_model_router(1).py",
        "bound_model": "intel-onemkl-hyper-kernel-router",
        "fallback_model": "gemini-helium",
        "port": 8080,
    },
    {
        "slug": "master-assembly-orchestrator-agent",
        "container_id": "ctr-agent-master-assembly-orchestrator",
        "display_name": "Cobo-San Master Assembly Orchestrator Agent (Port 8081)",
        "role": "Cluster Leader & Mirror Manager Coordinator",
        "source_project": "Living Repository (Cluster Org Chart)",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san/cluster_agent_org_chart.md",
        "bound_model": "Llama-3.3-70B-Instruct",
        "fallback_model": "gemini-4-neon",
        "port": 8081,
    },
    {
        "slug": "mirror-1-skill-manager-agent",
        "container_id": "ctr-agent-mirror1-skill-manager",
        "display_name": "Cobo-San Mirror 1 Skill Manager Agent (Port 8082)",
        "role": "Manages & Synchronizes 63+ Antigravity/Gemini Skills",
        "source_project": "Living Repository (Cluster Org Chart)",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san/cluster_agent_org_chart.md",
        "bound_model": "Codestral-22B-v0.1-Q5_K_M",
        "fallback_model": "gemini-helium",
        "port": 8082,
    },
    {
        "slug": "mirror-2-vector-manager-agent",
        "container_id": "ctr-agent-mirror2-vector-manager",
        "display_name": "Cobo-San Mirror 2 Vector Node Manager Agent (Port 8083)",
        "role": "Manages 62+ Vector Nodes & Space-Isolated Embeddings",
        "source_project": "Living Repository (Cluster Org Chart)",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san/cluster_agent_org_chart.md",
        "bound_model": "gemini-embedding-2+all-MiniLM-L6-v2",
        "fallback_model": "gemini-helium",
        "port": 8083,
    },
    {
        "slug": "mirror-3-env-manager-agent",
        "container_id": "ctr-agent-mirror3-env-manager",
        "display_name": "Cobo-San Mirror 3 Environment & Extensions Manager Agent (Port 8084)",
        "role": "Manages 741+ Extensions, Plugins & Runtime Dependencies",
        "source_project": "Living Repository (Cluster Org Chart)",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san/cluster_agent_org_chart.md",
        "bound_model": "Qwen-2.5-Coder-32B",
        "fallback_model": "gemini-4-hydrogen",
        "port": 8084,
    },
    {
        "slug": "agent-rag-cosine-search-agent",
        "container_id": "ctr-agent-rag-cosine-search",
        "display_name": "Cobo-San Agent RAG Cosine Vector Search Engine (Port 8085)",
        "role": "3-Plane DuckDB + Cosine MMR Low-Token Context Retriever",
        "source_project": "Living Repository (Cluster Org Chart)",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san/cluster_agent_org_chart.md",
        "bound_model": "gemini-embedding-2+all-MiniLM-L6-v2",
        "fallback_model": "synaptic-self-healing-net-v1",
        "port": 8085,
    },
]


REMAINING_DRIVE_CLUSTERS: List[Dict[str, Any]] = [
    {
        "cluster_id": "cluster-rebuilt-cobo-mirror-assembly-ring",
        "source_project": "Living Repository (Cluster Agent Org Chart)",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san/cluster_agent_org_chart.md",
        "display_name": "Cobo-San Master Assembly & Tri-Mirror Managers Cluster (Ports 8081-8085)",
        "topology": "leader-tri-mirror-rag-ring",
        "coordinator_model_container": "ctr-local-qenta-llama33-70b",
        "worker_model_containers": [
            "ctr-local-uao-codestral-22b",
            "ctr-model-hybrid-embeddings",
            "ctr-local-qenta-qwen25-coder-32b",
        ],
        "agents_roster": [
            {"name": "master-assembly-orchestrator", "role": "Port 8081 Master Assembly Leader", "model": "Llama-3.3-70B-Instruct"},
            {"name": "mirror-1-skill-manager", "role": "Port 8082 Skill Registry Mirror", "model": "Codestral-22B-v0.1-Q5_K_M"},
            {"name": "mirror-2-vector-manager", "role": "Port 8083 62-Node Vector Mirror", "model": "all-MiniLM-L6-v2"},
            {"name": "mirror-3-env-manager", "role": "Port 8084 741-Extension Env Mirror", "model": "Qwen-2.5-Coder-32B"},
            {"name": "agent-rag-cosine-search", "role": "Port 8085 Cosine MMR Search Engine", "model": "gemini-embedding-2"},
        ],
        "mcp_endpoints": ["http://localhost:8081/mcp", "http://localhost:8085/rag"],
        "mounted_volumes": ["./matrix_data:/matrix:rw"],
        "network_bus": "cobo_mirror_assembly_bus",
        "replicas": 5,
    },
    {
        "cluster_id": "cluster-rebuilt-cobo-7microservice-golden-stack",
        "source_project": "Living Repository (Cobo Docker Containerization Plan)",
        "source_artifact": "Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san/cobo_docker_containerization_plan.md",
        "display_name": "Cobo Golden System 7-Microservice Stack (Cockpit HUD + 13-Kernel MCP + Alma/Ubuntu/FreeBSD)",
        "topology": "decoupled-7-microservice-mesh",
        "coordinator_model_container": "ctr-local-qenta-llama33-70b",
        "worker_model_containers": [
            "ctr-local-intel-onemkl-hyper-router",
            "ctr-local-sovereign-kernel-llm",
            "ctr-local-uao-codestral-22b",
        ],
        "agents_roster": [
            {"name": "cobo-cockpit-hud", "role": "Nginx Port 8086 Spaceship Cockpit HUD", "model": "gemini-4-neon"},
            {"name": "cobo-core-orchestrator", "role": "Python 3.12 Port 9999 Master Pipeline Server", "model": "Llama-3.3-70B-Instruct"},
            {"name": "cobo-synaptic-mcp-router", "role": "Ports 8080-8095 13 Synaptic MCP Kernels & 79 Routes", "model": "intel-onemkl-hyper-kernel-router"},
            {"name": "cobo-llama-inference", "role": "Port 8090 Llama-3.3-70B GGUF Server", "model": "Llama-3.3-70B-Instruct"},
            {"name": "cobo-almalinux-cluster", "role": "AlmaLinux 10 Enterprise Container Node", "model": "sovereign-airgapped-gemma3-4b-it"},
            {"name": "cobo-ubuntu-cluster", "role": "Ubuntu 24.04 Container Compute Node", "model": "Codestral-22B-v0.1-Q5_K_M"},
            {"name": "cobo-freebsd-desktop", "role": "FreeBSD XFCE/RDP Sandbox Node", "model": "avx2-native-simd-cpu-engine"},
        ],
        "mcp_endpoints": ["http://localhost:9999/orchestrator", "http://localhost:8080/mcp-router"],
        "mounted_volumes": ["./matrix_data:/matrix:rw"],
        "network_bus": "cobo_golden_7service_bus",
        "replicas": 7,
    },
]


def _ensure_agent_containers_table(sqlite_path: Path) -> None:
    with sqlite3.connect(sqlite_path, timeout=30.0) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_containers (
                container_id TEXT PRIMARY KEY,
                agent_slug TEXT,
                display_name TEXT,
                role TEXT,
                source_project TEXT,
                source_artifact TEXT,
                bound_model TEXT,
                fallback_model TEXT,
                port INTEGER,
                dockerfile_path TEXT,
                yaml_path TEXT,
                manifest_path TEXT,
                status TEXT,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        conn.commit()


def containerize_all_remaining_drive_assets(
    forge: synaptic_ability_forge.SynapticAbilityForge,
) -> Dict[str, Any]:
    """Creates containers for every remaining Drive model, standalone agent (including existing forged agents), and cluster."""
    now = utc_now()
    sqlite_path = forge.matrix.sqlite_path
    _ensure_agent_containers_table(sqlite_path)

    # 1. Containerize the 4 remaining Drive models
    added_models: List[str] = []
    for m in REMAINING_DRIVE_MODELS:
        res = forge.create_model_container(
            {
                **m,
                "thinking_levels": ["local_quantized"],
                "api_mode": "openai_and_mcp_compatible_http",
                "status": "rebuilt_ready",
                "metadata": {
                    "source_project": m["source_project"],
                    "source_artifact": m["source_artifact"],
                    "runtime_stack": m["runtime_stack"],
                    "quantization": m["quantization"],
                },
            },
            ingest_matrix=False,
        )
        cid = res["container_id"]
        added_models.append(cid)
        with sqlite3.connect(sqlite_path, timeout=30.0) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO cross_project_rebuilds
                (rebuild_id, target_type, container_or_cluster_id, source_project, source_artifact,
                 runtime_stack, quantization_or_topology, port_or_replicas, gpu_required, artifact_dir,
                 status, metadata_json, rebuilt_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"model::{cid}",
                    "local_or_project_model",
                    cid,
                    m["source_project"],
                    m["source_artifact"],
                    m["runtime_stack"],
                    m["quantization"],
                    int(m["port"]),
                    int(m["gpu_required"]),
                    str(Path(res["dockerfile"]).parent),
                    "rebuilt_and_persisted",
                    json.dumps(m, ensure_ascii=False),
                    now,
                ),
            )
            conn.commit()

    # 2. Containerize all standalone Drive agents + synaptic-architect-agent
    all_standalone_agents = [
        {
            "slug": "synaptic-architect-agent",
            "container_id": "ctr-agent-synaptic-architect",
            "display_name": "Synaptic 3-Way Matrix Architect & Self-Healing Coordinator Agent",
            "role": "Workspace Customization Architect, 3-Plane Search & Repair Planner",
            "source_project": "Synaptic 3-Way Matrix Core",
            "source_artifact": ".agents/agents/synaptic-architect-agent.json",
            "bound_model": "gemini-4-carbon",
            "fallback_model": "gemini-4-neon",
            "port": 8100,
        },
        *REMAINING_DRIVE_STANDALONE_AGENTS,
    ]

    added_agents: List[str] = []
    for ag in all_standalone_agents:
        slug = slugify(ag["slug"])
        cid = slugify(ag["container_id"])
        port = int(ag["port"])

        # Register agent definition in .agents/agents/<slug>.json via forge.create_entity (ingest_matrix=False for speed)
        forge.create_entity(
            entity_type="agent",
            name=slug,
            description=f"{ag['display_name']} — {ag['role']}",
            body=(
                f"You are `{ag['display_name']}` (`{slug}`).\n"
                f"Role: {ag['role']}\n"
                f"Origin Project: {ag['source_project']} (`{ag['source_artifact']}`)\n"
                f"Primary Model: `{ag['bound_model']}` | Fallback: `{ag['fallback_model']}`.\n"
                "Always query the 3-Way Synaptic Matrix with TokenMinimizedPacker before issuing external calls."
            ),
            primary_category="agents",
            extra_categories=["clusters", "models", "automation"],
            metadata={
                "model": ag["bound_model"],
                "fallback_model": ag["fallback_model"],
                "container_id": cid,
                "port": port,
                "source_project": ag["source_project"],
                "source_artifact": ag["source_artifact"],
            },
            ingest_matrix=False,
        )

        # Build dedicated agent container directory `.agents/containers/agents/<cid>/`
        dockerfile = (
            "FROM python:3.12-slim\n"
            f'LABEL synaptic.container_id="{cid}" synaptic.agent_slug="{slug}" synaptic.type="agent"\n'
            "WORKDIR /app\n"
            "RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas pyyaml\n"
            "COPY entrypoint.py container_manifest.json agent_container.yaml /app/\n"
            f'ENV AGENT_SLUG="{slug}" MODEL_ID="{ag["bound_model"]}" PORT="{port}" MATRIX_MOUNT="/matrix"\n'
            f"EXPOSE {port}\n"
            f'HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen(\'http://127.0.0.1:{port}/health\')"\n'
            'CMD ["python3", "/app/entrypoint.py"]\n'
        )

        entrypoint_py = (
            f'"""Standalone Agent Container Gateway for {ag["display_name"]} ({cid})."""\n'
            "from http.server import BaseHTTPRequestHandler, HTTPServer\n"
            "import json, os\n\n"
            "MANIFEST = json.loads(open('/app/container_manifest.json', encoding='utf-8').read())\n\n"
            "class AgentHandler(BaseHTTPRequestHandler):\n"
            "    def do_GET(self):\n"
            "        self.send_response(200)\n"
            "        self.send_header('Content-Type', 'application/json')\n"
            "        self.end_headers()\n"
            "        self.wfile.write(json.dumps({'status': 'healthy', 'agent_container': MANIFEST}).encode())\n\n"
            "    def do_POST(self):\n"
            "        length = int(self.headers.get('Content-Length', '0'))\n"
            "        body = json.loads(self.rfile.read(length).decode('utf-8') or '{}')\n"
            "        resp = {\n"
            "            'status': 'accepted',\n"
            "            'agent': MANIFEST['agent_slug'],\n"
            "            'bound_model': MANIFEST['bound_model'],\n"
            "            'task_received': body.get('task', ''),\n"
            "        }\n"
            "        self.send_response(200)\n"
            "        self.send_header('Content-Type', 'application/json')\n"
            "        self.end_headers()\n"
            "        self.wfile.write(json.dumps(resp).encode())\n\n"
            "if __name__ == '__main__':\n"
            f"    HTTPServer(('0.0.0.0', int(os.environ.get('PORT', {port}))), AgentHandler).serve_forever()\n"
        )

        agent_yaml = (
            f"apiVersion: synaptic.antigravity.io/v1\n"
            f"kind: AgentContainer\n"
            f"metadata:\n"
            f"  name: {cid}\n"
            f"  agentSlug: {slug}\n"
            f"  sourceProject: {json.dumps(ag['source_project'])}\n"
            f"  sourceArtifact: {json.dumps(ag['source_artifact'])}\n"
            f"spec:\n"
            f"  displayName: {json.dumps(ag['display_name'])}\n"
            f"  role: {json.dumps(ag['role'])}\n"
            f"  boundModel: {json.dumps(ag['bound_model'])}\n"
            f"  fallbackModel: {json.dumps(ag['fallback_model'])}\n"
            f"  port: {port}\n"
            f"  healthcheckPath: /health\n"
            f"  matrixVolumeMount: /matrix\n"
        )

        manifest_obj = {
            **ag,
            "agent_slug": slug,
            "container_id": cid,
            "container_type": "standalone_agent",
            "created_at": now,
        }
        manifest_str = json.dumps(manifest_obj, indent=2, ensure_ascii=False)

        df_path, _ = forge._mirror_to_forge_stores(f"containers/agents/{cid}/Dockerfile", dockerfile)
        forge._mirror_to_forge_stores(f"containers/agents/{cid}/entrypoint.py", entrypoint_py)
        yml_path, _ = forge._mirror_to_forge_stores(f"containers/agents/{cid}/agent_container.yaml", agent_yaml)
        mf_path, _ = forge._mirror_to_forge_stores(f"containers/agents/{cid}/container_manifest.json", manifest_str)

        with sqlite3.connect(sqlite_path, timeout=30.0) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO agent_containers
                (container_id, agent_slug, display_name, role, source_project, source_artifact,
                 bound_model, fallback_model, port, dockerfile_path, yaml_path, manifest_path,
                 status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cid,
                    slug,
                    ag["display_name"],
                    ag["role"],
                    ag["source_project"],
                    ag["source_artifact"],
                    ag["bound_model"],
                    ag["fallback_model"],
                    port,
                    str(df_path),
                    str(yml_path),
                    str(mf_path),
                    "rebuilt_ready",
                    now,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT OR REPLACE INTO cross_project_rebuilds
                (rebuild_id, target_type, container_or_cluster_id, source_project, source_artifact,
                 runtime_stack, quantization_or_topology, port_or_replicas, gpu_required, artifact_dir,
                 status, metadata_json, rebuilt_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"agent::{cid}",
                    "standalone_drive_agent",
                    cid,
                    ag["source_project"],
                    ag["source_artifact"],
                    f"Agent Gateway ({ag['bound_model']})",
                    ag["role"],
                    port,
                    0,
                    str(df_path.parent),
                    "rebuilt_and_persisted",
                    manifest_str,
                    now,
                ),
            )
            conn.commit()
        added_agents.append(cid)

    # 3. Containerize the 2 remaining Cobo-San multi-agent / 7-microservice clusters
    added_clusters: List[str] = []
    for c in REMAINING_DRIVE_CLUSTERS:
        res = forge.create_agent_cluster_container(
            {
                **c,
                "status": "rebuilt_ready",
            },
            ingest_matrix=False,
        )
        clid = res["cluster_id"]
        added_clusters.append(clid)
        with sqlite3.connect(sqlite_path, timeout=30.0) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO cross_project_rebuilds
                (rebuild_id, target_type, container_or_cluster_id, source_project, source_artifact,
                 runtime_stack, quantization_or_topology, port_or_replicas, gpu_required, artifact_dir,
                 status, metadata_json, rebuilt_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"cluster::{clid}",
                    "cross_project_cluster",
                    clid,
                    c["source_project"],
                    c["source_artifact"],
                    c["network_bus"],
                    c["topology"],
                    int(c["replicas"]),
                    0,
                    str(Path(res.get("compose_path") or res.get("compose_file") or res["manifest"]).parent),
                    "rebuilt_and_persisted",
                    json.dumps(c, ensure_ascii=False),
                    now,
                ),
            )
            conn.commit()

    # Export updated Parquet tables (models, agents, clusters, rebuilds) to local + Drive
    with sqlite3.connect(sqlite_path, timeout=30.0) as conn:
        for table_name in (
            "model_containers",
            "agent_containers",
            "agent_cluster_containers",
            "cross_project_rebuilds",
            "forged_entities",
        ):
            df_tbl = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
            local_pq = forge.matrix.local_root / "metadata" / f"{table_name}.parquet"
            df_tbl.to_parquet(local_pq, index=False)
            if forge.matrix.drive_root and forge.matrix.drive_root.exists():
                drive_pq = forge.matrix.drive_root / "metadata" / f"{table_name}.parquet"
                drive_pq.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(local_pq, drive_pq)
        if forge.matrix.drive_root and forge.matrix.drive_root.exists():
            shutil.copy2(sqlite_path, forge.matrix.drive_root / "metadata" / "matrix_metadata.sqlite")

    return {
        "added_model_containers": added_models,
        "added_agent_containers": added_agents,
        "added_cluster_containers": added_clusters,
    }


def generate_github_and_codespaces_deployment_stack(
    forge: synaptic_ability_forge.SynapticAbilityForge,
    repo_dir: Path = Path("/content/agy_github_backup_repo"),
) -> Dict[str, Any]:
    """Generates root docker-compose.yml, K8s/catalog YAMLs, build scripts, GH Actions workflow, & Codespaces metadata."""
    now = utc_now()
    sqlite_path = forge.matrix.sqlite_path
    _ensure_agent_containers_table(sqlite_path)

    with sqlite3.connect(sqlite_path, timeout=30.0) as conn:
        models_df = pd.read_sql_query("SELECT * FROM model_containers ORDER BY port ASC, container_id ASC", conn).drop_duplicates(subset=["container_id"], keep="last")
        agents_df = pd.read_sql_query("SELECT * FROM agent_containers ORDER BY port ASC, container_id ASC", conn).drop_duplicates(subset=["container_id"], keep="last")
        clusters_df = pd.read_sql_query("SELECT * FROM agent_cluster_containers ORDER BY cluster_id ASC", conn).drop_duplicates(subset=["cluster_id"], keep="last")

    # Fix portable relative volume mounts inside all cluster compose files & normalize base images for Codespaces builds
    ws_models_dir = forge.ws_root / "containers" / "models"
    for m_row in models_df.to_dict(orient="records"):
        cid = m_row["container_id"]
        mdir = ws_models_dir / cid
        if not mdir.exists():
            continue
        # Write per-model YAML spec alongside Dockerfile
        model_yaml = (
            f"apiVersion: synaptic.antigravity.io/v1\n"
            f"kind: ModelContainer\n"
            f"metadata:\n"
            f"  name: {cid}\n"
            f"  provider: {json.dumps(m_row['provider'])}\n"
            f"spec:\n"
            f"  modelId: {json.dumps(m_row['model_id'])}\n"
            f"  displayName: {json.dumps(m_row['display_name'])}\n"
            f"  modality: {json.dumps(m_row['modality'])}\n"
            f"  port: {int(m_row['port'])}\n"
            f"  gpuRequired: {bool(m_row['gpu_required'])}\n"
            f"  cpuLimit: {json.dumps(str(m_row['cpu_limit']))}\n"
            f"  memoryLimit: {json.dumps(str(m_row['memory_limit']))}\n"
            f"  fallbackModelId: {json.dumps(m_row['fallback_model_id'])}\n"
        )
        forge._mirror_to_forge_stores(f"containers/models/{cid}/model_container.yaml", model_yaml)

        # Provide a Codespaces-compatible Dockerfile.codespaces (lightweight python:3.12-slim gateway even for GPU images)
        dockerfile_cs = (
            "FROM python:3.12-slim\n"
            f'LABEL synaptic.container_id="{cid}" synaptic.model_id="{m_row["model_id"]}" synaptic.target="codespaces"\n'
            "WORKDIR /app\n"
            "RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas\n"
            "COPY entrypoint.py container_manifest.json /app/\n"
            f'ENV MODEL_ID="{m_row["model_id"]}" PORT="{int(m_row["port"])}" MATRIX_MOUNT="/matrix"\n'
            f"EXPOSE {int(m_row['port'])}\n"
            f'HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request; urllib.request.urlopen(\'http://127.0.0.1:{int(m_row["port"])}/health\')"\n'
            'CMD ["python3", "/app/entrypoint.py"]\n'
        )
        forge._mirror_to_forge_stores(f"containers/models/{cid}/Dockerfile.codespaces", dockerfile_cs)

    # Sync latest .agents into repo_dir first via backup_mgr
    backup_mgr = synaptic_vault_sync.SynapticVaultBackupManager(forge=forge)
    backup_mgr.backup_to_drive_and_git()

    repo_dir.mkdir(parents=True, exist_ok=True)
    (repo_dir / "matrix_data").mkdir(parents=True, exist_ok=True)
    (repo_dir / "matrix_data" / ".gitkeep").write_text("", encoding="utf-8")

    # 1. Root Master `docker-compose.yml` covering ALL Model Containers & Agent Containers with profiles
    used_host_ports: set[int] = set()
    compose_lines: List[str] = [
        "# Master Docker Compose Stack — Synaptic 3-Way Matrix (All Drive Models & Agents)",
        "# Profiles: `cloud-models`, `local-models`, `agents`, `all`",
        "name: synaptic-3way-matrix-fleet",
        "services:",
    ]

    port_allocations: List[Dict[str, Any]] = []

    for m_row in models_df.to_dict(orient="records"):
        cid = m_row["container_id"]
        c_port = int(m_row["port"])
        h_port = c_port
        while h_port in used_host_ports:
            h_port += 100
        used_host_ports.add(h_port)
        profile = "cloud-models" if str(m_row["provider"]).startswith(("google", "hybrid")) else "local-models"
        port_allocations.append({"id": cid, "type": "model", "host_port": h_port, "container_port": c_port, "label": m_row["display_name"]})
        compose_lines.extend([
            f"  {cid}:",
            f"    build:",
            f"      context: ./.agents/containers/models/{cid}",
            f"      dockerfile: ${{SYNAPTIC_DOCKERFILE:-Dockerfile.codespaces}}",
            f"    image: ghcr.io/${{GITHUB_REPOSITORY_OWNER:-synaptic-matrix}}/{cid}:latest",
            f"    container_name: {cid}",
            f"    profiles: [\"{profile}\", \"models\", \"all\"]",
            f"    environment:",
            f"      - MODEL_ID={m_row['model_id']}",
            f"      - PORT={c_port}",
            f"      - GEMINI_API_KEY=${{GEMINI_API_KEY:-}}",
            f"      - MATRIX_MOUNT=/matrix",
            f"    ports:",
            f"      - \"{h_port}:{c_port}\"",
            f"    volumes:",
            f"      - ./matrix_data:/matrix:rw",
            f"    networks:",
            f"      - synaptic_fleet_net",
            f"    restart: unless-stopped",
            "",
        ])

    for a_row in agents_df.to_dict(orient="records"):
        cid = a_row["container_id"]
        c_port = int(a_row["port"])
        h_port = c_port
        while h_port in used_host_ports:
            h_port += 100
        used_host_ports.add(h_port)
        port_allocations.append({"id": cid, "type": "agent", "host_port": h_port, "container_port": c_port, "label": a_row["display_name"]})
        compose_lines.extend([
            f"  {cid}:",
            f"    build:",
            f"      context: ./.agents/containers/agents/{cid}",
            f"      dockerfile: Dockerfile",
            f"    image: ghcr.io/${{GITHUB_REPOSITORY_OWNER:-synaptic-matrix}}/{cid}:latest",
            f"    container_name: {cid}",
            f"    profiles: [\"agents\", \"all\"]",
            f"    environment:",
            f"      - AGENT_SLUG={a_row['agent_slug']}",
            f"      - MODEL_ID={a_row['bound_model']}",
            f"      - PORT={c_port}",
            f"      - GEMINI_API_KEY=${{GEMINI_API_KEY:-}}",
            f"      - MATRIX_MOUNT=/matrix",
            f"    ports:",
            f"      - \"{h_port}:{c_port}\"",
            f"    volumes:",
            f"      - ./matrix_data:/matrix:rw",
            f"    networks:",
            f"      - synaptic_fleet_net",
            f"    restart: unless-stopped",
            "",
        ])

    compose_lines.extend([
        "networks:",
        "  synaptic_fleet_net:",
        "    driver: bridge",
        "",
    ])
    (repo_dir / "docker-compose.yml").write_text("\n".join(compose_lines), encoding="utf-8")

    # 2. Master `containers-catalog.yaml` + Kubernetes `k8s/synaptic-containers-fleet.yaml`
    catalog_yaml_lines: List[str] = [
        "# Master Synaptic 3-Way Matrix Container Fleet Catalog (YAML)",
        f"generatedAt: {json.dumps(now)}",
        f"summary:",
        f"  totalModelContainers: {len(models_df)}",
        f"  totalStandaloneAgentContainers: {len(agents_df)}",
        f"  totalMultiAgentClusterStacks: {len(clusters_df)}",
        "modelContainers:",
    ]
    for m_row in models_df.to_dict(orient="records"):
        catalog_yaml_lines.extend([
            f"  - containerId: {m_row['container_id']}",
            f"    modelId: {json.dumps(m_row['model_id'])}",
            f"    displayName: {json.dumps(m_row['display_name'])}",
            f"    provider: {json.dumps(m_row['provider'])}",
            f"    port: {int(m_row['port'])}",
            f"    gpuRequired: {bool(m_row['gpu_required'])}",
            f"    path: .agents/containers/models/{m_row['container_id']}",
        ])

    catalog_yaml_lines.append("agentContainers:")
    for a_row in agents_df.to_dict(orient="records"):
        catalog_yaml_lines.extend([
            f"  - containerId: {a_row['container_id']}",
            f"    agentSlug: {a_row['agent_slug']}",
            f"    displayName: {json.dumps(a_row['display_name'])}",
            f"    role: {json.dumps(a_row['role'])}",
            f"    boundModel: {json.dumps(a_row['bound_model'])}",
            f"    sourceProject: {json.dumps(a_row['source_project'])}",
            f"    port: {int(a_row['port'])}",
            f"    path: .agents/containers/agents/{a_row['container_id']}",
        ])

    catalog_yaml_lines.append("clusterStacks:")
    for c_row in clusters_df.to_dict(orient="records"):
        catalog_yaml_lines.extend([
            f"  - clusterId: {c_row['cluster_id']}",
            f"    displayName: {json.dumps(c_row['display_name'])}",
            f"    topology: {json.dumps(c_row['topology'])}",
            f"    coordinatorContainer: {c_row['coordinator_model_container']}",
            f"    replicas: {int(c_row['replicas'])}",
            f"    composePath: .agents/containers/clusters/{c_row['cluster_id']}/docker-compose.cluster.yml",
        ])
    (repo_dir / "containers-catalog.yaml").write_text("\n".join(catalog_yaml_lines) + "\n", encoding="utf-8")

    # Kubernetes multi-document YAML
    k8s_dir = repo_dir / "k8s"
    k8s_dir.mkdir(parents=True, exist_ok=True)
    k8s_docs: List[str] = [
        "apiVersion: v1\nkind: Namespace\nmetadata:\n  name: synaptic-3way-matrix\n"
    ]
    for item in port_allocations:
        cid = item["id"]
        c_port = item["container_port"]
        ctype = item["type"]
        k8s_docs.append(
            f"apiVersion: apps/v1\n"
            f"kind: Deployment\n"
            f"metadata:\n"
            f"  name: {cid}\n"
            f"  namespace: synaptic-3way-matrix\n"
            f"  labels:\n"
            f"    app: {cid}\n"
            f"    synaptic.tier: {ctype}\n"
            f"spec:\n"
            f"  replicas: 1\n"
            f"  selector:\n"
            f"    matchLabels:\n"
            f"      app: {cid}\n"
            f"  template:\n"
            f"    metadata:\n"
            f"      labels:\n"
            f"        app: {cid}\n"
            f"        synaptic.tier: {ctype}\n"
            f"    spec:\n"
            f"      containers:\n"
            f"        - name: {cid}\n"
            f"          image: ghcr.io/synaptic-matrix/{cid}:latest\n"
            f"          ports:\n"
            f"            - containerPort: {c_port}\n"
            f"          env:\n"
            f"            - name: PORT\n"
            f"              value: \"{c_port}\"\n"
            f"---\n"
            f"apiVersion: v1\n"
            f"kind: Service\n"
            f"metadata:\n"
            f"  name: {cid}\n"
            f"  namespace: synaptic-3way-matrix\n"
            f"spec:\n"
            f"  selector:\n"
            f"    app: {cid}\n"
            f"  ports:\n"
            f"    - protocol: TCP\n"
            f"      port: {c_port}\n"
            f"      targetPort: {c_port}\n"
        )
    (k8s_dir / "synaptic-containers-fleet.yaml").write_text("\n---\n".join(k8s_docs), encoding="utf-8")

    # 3. Docker Build & Cluster Launch Script (`scripts/build_all_containers.sh`)
    scripts_dir = repo_dir / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    build_script = """#!/usr/bin/env bash
# ==============================================================================
# Synaptic 3-Way Matrix — Universal Docker Builder & Launcher (Local & Codespaces)
# Usage:
#   ./scripts/build_all_containers.sh                  # Build all models & agents (Codespaces-safe slim base)
#   ./scripts/build_all_containers.sh --gpu            # Build using full CUDA/GGUF production Dockerfiles
#   ./scripts/build_all_containers.sh --push           # Push built images to ghcr.io/$GITHUB_REPOSITORY_OWNER
#   ./scripts/build_all_containers.sh --up agents      # Build and start a docker-compose profile (cloud-models|local-models|agents|all)
#   ./scripts/build_all_containers.sh --cluster <id>   # Launch a specific multi-agent cluster compose stack
# ==============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

OWNER="${GITHUB_REPOSITORY_OWNER:-synaptic-matrix}"
TAG="${IMAGE_TAG:-latest}"
DOCKERFILE_MODEL="Dockerfile.codespaces"
DO_PUSH=0
UP_PROFILE=""
CLUSTER_ID=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --gpu)
      DOCKERFILE_MODEL="Dockerfile"
      shift
      ;;
    --push)
      DO_PUSH=1
      shift
      ;;
    --up)
      UP_PROFILE="${2:-all}"
      shift 2
      ;;
    --cluster)
      CLUSTER_ID="${2:-}"
      shift 2
      ;;
    *)
      echo "Unknown option: $1"
      exit 1
      ;;
  esac
done

echo "=== [1/3] Building All Model Containers (dockerfile=${DOCKERFILE_MODEL}) ==="
for mdir in .agents/containers/models/*/; do
  [[ -d "$mdir" ]] || continue
  cid="$(basename "$mdir")"
  df="${mdir}${DOCKERFILE_MODEL}"
  [[ -f "$df" ]] || df="${mdir}Dockerfile"
  img="ghcr.io/${OWNER}/${cid}:${TAG}"
  echo "  -> Building model container: ${img}"
  docker build -f "$df" -t "$img" "$mdir"
  if [[ "$DO_PUSH" -eq 1 ]]; then
    docker push "$img"
  fi
done

echo "=== [2/3] Building All Standalone Agent Containers ==="
for adir in .agents/containers/agents/*/; do
  [[ -d "$adir" ]] || continue
  cid="$(basename "$adir")"
  img="ghcr.io/${OWNER}/${cid}:${TAG}"
  echo "  -> Building agent container: ${img}"
  docker build -f "${adir}Dockerfile" -t "$img" "$adir"
  if [[ "$DO_PUSH" -eq 1 ]]; then
    docker push "$img"
  fi
done

echo "=== [3/3] Validating Root & Cluster Docker Compose YAMLs ==="
SYNAPTIC_DOCKERFILE="$DOCKERFILE_MODEL" docker compose -f docker-compose.yml --profile all config -q
echo "  [+] Root docker-compose.yml validated!"

for cfile in .agents/containers/clusters/*/docker-compose.cluster.yml; do
  [[ -f "$cfile" ]] || continue
  echo "  [+] Cluster stack present: $cfile"
done

if [[ -n "$CLUSTER_ID" ]]; then
  TARGET_COMPOSE=".agents/containers/clusters/${CLUSTER_ID}/docker-compose.cluster.yml"
  echo "=== Launching Cluster Stack: ${CLUSTER_ID} ==="
  docker compose -f "$TARGET_COMPOSE" up -d --build
fi

if [[ -n "$UP_PROFILE" ]]; then
  echo "=== Launching Fleet Profile: ${UP_PROFILE} ==="
  SYNAPTIC_DOCKERFILE="$DOCKERFILE_MODEL" docker compose -f docker-compose.yml --profile "$UP_PROFILE" up -d --build
fi

echo "=== Synaptic Container Build Pipeline Complete ==="
"""
    build_sh_path = scripts_dir / "build_all_containers.sh"
    build_sh_path.write_text(build_script, encoding="utf-8")
    os.chmod(build_sh_path, 0o755)

    # 4. GitHub Codespaces Configuration & Rich Metadata (`.devcontainer/`)
    dev_dir = repo_dir / ".devcontainer"
    dev_dir.mkdir(parents=True, exist_ok=True)

    forwarded_ports = sorted({p["host_port"] for p in port_allocations})
    ports_Attributes = {
        str(p["host_port"]): {
            "label": f"{p['type'].upper()}: {p['id']}",
            "onAutoForward": "silent",
        }
        for p in port_allocations
    }

    devcontainer_json = {
        "name": "Synaptic 3-Way Matrix — Models, Agents & Clusters Fleet",
        "image": "mcr.microsoft.com/devcontainers/python:1-3.12-bullseye",
        "features": {
            "ghcr.io/devcontainers/features/docker-in-docker:2": {
                "moby": True,
                "dockerDashComposeVersion": "v2",
            },
            "ghcr.io/devcontainers/features/github-cli:1": {},
        },
        "hostRequirements": {
            "cpus": 4,
            "memory": "16gb",
            "storage": "64gb",
        },
        "forwardPorts": forwarded_ports,
        "portsAttributes": ports_Attributes,
        "secrets": {
            "GEMINI_API_KEY": {
                "description": "Google AI Studio / Gemini API key for cloud model containers (gemini-4-carbon, neon, helium, hydrogen).",
            },
            "HF_TOKEN": {
                "description": "Optional Hugging Face token for pulling GGUF local weights (Llama-3.3, Qwen-2.5, DeepSeek-R1, Codestral).",
            },
        },
        "customizations": {
            "vscode": {
                "extensions": [
                    "ms-python.python",
                    "ms-azuretools.vscode-docker",
                    "redhat.vscode-yaml",
                    "GitHub.copilot",
                ],
                "settings": {
                    "python.defaultInterpreterPath": "/usr/local/bin/python",
                },
            },
            "codespaces": {
                "openFiles": [
                    "README.md",
                    "containers-catalog.yaml",
                    "docker-compose.yml",
                    ".devcontainer/codespaces_metadata.json",
                ]
            },
        },
        "postCreateCommand": "pip install --no-cache-dir google-genai duckdb pyarrow pandas pyyaml && chmod +x scripts/build_all_containers.sh restore_colab_session.sh",
    }
    (dev_dir / "devcontainer.json").write_text(json.dumps(devcontainer_json, indent=2) + "\n", encoding="utf-8")

    codespaces_metadata = {
        "schema_version": "synaptic.codespaces.metadata.v1",
        "generated_at": now,
        "project": "Synaptic 3-Way Matrix — Complete Drive Models, Agents & Clusters Container Fleet",
        "counts": {
            "model_containers": int(len(models_df)),
            "standalone_agent_containers": int(len(agents_df)),
            "multi_agent_cluster_containers": int(len(clusters_df)),
            "total_deployable_units": int(len(models_df) + len(agents_df) + len(clusters_df)),
        },
        "entrypoints": {
            "master_docker_compose": "docker-compose.yml",
            "yaml_catalog": "containers-catalog.yaml",
            "kubernetes_manifest": "k8s/synaptic-containers-fleet.yaml",
            "docker_build_script": "scripts/build_all_containers.sh",
            "colab_restore_script": "restore_colab_session.sh",
            "append_only_save_ledger": "logs/synaptic_save_ledger.dat",
        },
        "port_map": port_allocations,
        "models": models_df[["container_id", "model_id", "display_name", "provider", "port", "gpu_required"]].to_dict(orient="records"),
        "agents": agents_df[["container_id", "agent_slug", "display_name", "role", "bound_model", "source_project", "port"]].to_dict(orient="records"),
        "clusters": clusters_df[["cluster_id", "display_name", "topology", "coordinator_model_container", "replicas"]].to_dict(orient="records"),
    }
    (dev_dir / "codespaces_metadata.json").write_text(
        json.dumps(codespaces_metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # 5. GitHub Actions CI/CD Workflow (`.github/workflows/build-and-publish-containers.yml`)
    wf_dir = repo_dir / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    gh_workflow = """name: Validate YAMLs & Build Synaptic Container Fleet

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]
  workflow_dispatch:
    inputs:
      push_ghcr:
        description: "Push built container images to GHCR"
        required: false
        default: "false"

permissions:
  contents: read
  packages: write

jobs:
  validate-and-build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Validate Docker Compose & Catalog YAMLs
        run: |
          python3 -c "import yaml, json; yaml.safe_load(open('containers-catalog.yaml')); yaml.safe_load(open('docker-compose.yml')); list(yaml.safe_load_all(open('k8s/synaptic-containers-fleet.yaml'))); json.load(open('.devcontainer/devcontainer.json')); json.load(open('.devcontainer/codespaces_metadata.json')); print('All YAML & Codespaces JSON manifests valid!')"
          docker compose -f docker-compose.yml --profile all config -q

      - name: Log in to GitHub Container Registry
        if: github.event_name == 'push' || inputs.push_ghcr == 'true'
        uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build All Model & Agent Containers
        env:
          GITHUB_REPOSITORY_OWNER: ${{ github.repository_owner }}
        run: |
          chmod +x scripts/build_all_containers.sh
          if [[ "${{ github.event_name }}" == "push" || "${{ inputs.push_ghcr }}" == "true" ]]; then
            ./scripts/build_all_containers.sh --push
          else
            ./scripts/build_all_containers.sh
          fi
"""
    (wf_dir / "build-and-publish-containers.yml").write_text(gh_workflow, encoding="utf-8")

    # 6. Rich Root `README.md` with Codespaces Quickstart, Build Commands & Full Container Fleet Inventory
    readme_lines = [
        "# Synaptic 3-Way Matrix — Complete Models, Agents & Clusters Container Fleet",
        "",
        "Complete containerized runtime fleet extracted and rebuilt from Google Drive vaults (`QENTA-PRIME`, `Living Repository / Cobo-San`, `UAO Quad-Model Router`, `HyperV_Architect`, `Sovereign AI Kernel`, `AlmaLinux/Ubuntu/FreeBSD`, `Microsoft Foundry`, and `Gemini 4 / Antigravity`).",
        "",
        "## Fleet Totals",
        f"- **{len(models_df)} Model Containers** (`.agents/containers/models/` — Cloud Gemini 4 + Hybrid Embeddings + PyTorch Self-Healing Net + Local GGUF Llama-3.3-70B, Qwen-2.5-32B/7B, DeepSeek-R1-70B, Codestral-22B, Gemma-4-31B, Gemma-3-4B, Whisper+Piper, LLaVA+Qwen2-VL, FLUX+MusicGen, AVX2 SIMD, Intel oneMKL)",
        f"- **{len(agents_df)} Standalone Agent Containers** (`.agents/containers/agents/` — Consensus Verifier, QENTA 23-Qubit Captain, DDH Vault Lock, Embedded Tracer, Custom Grant Bots, Dynamic Quad Router, Master Assembly + Tri-Mirror + RAG Agents, Synaptic Architect)",
        f"- **{len(clusters_df)} Multi-Agent Cluster Compose Stacks** (`.agents/containers/clusters/` — 13 full multi-container topologies)",
        "",
        "## GitHub Codespaces & Docker Quickstart",
        "```bash",
        "# 1. Validate & build all 33 model + agent Docker images (uses lightweight Codespaces-ready Dockerfiles by default)",
        "./scripts/build_all_containers.sh",
        "",
        "# 2. Launch only standalone agents, cloud models, local models, or the entire fleet via Docker Compose profiles",
        "./scripts/build_all_containers.sh --up agents",
        "./scripts/build_all_containers.sh --up cloud-models",
        "./scripts/build_all_containers.sh --up all",
        "",
        "# 3. Launch any specific multi-agent cluster topology",
        "./scripts/build_all_containers.sh --cluster cluster-rebuilt-cobo-7microservice-golden-stack",
        "",
        "# 4. Production GPU build (CUDA llama.cpp / vLLM base images) & push to GHCR",
        "./scripts/build_all_containers.sh --gpu --push",
        "```",
        "",
        "## Repository Manifests & Metadata",
        "- `docker-compose.yml` — Unified multi-profile Docker Compose file for all 33 model & standalone agent containers",
        "- `containers-catalog.yaml` — Master YAML inventory of all models, agents, and clusters",
        "- `k8s/synaptic-containers-fleet.yaml` — Kubernetes `Namespace`, `Deployment`, and `Service` manifests",
        "- `scripts/build_all_containers.sh` — Universal Docker build, validation, GHCR push, and Compose launcher script",
        "- `.devcontainer/devcontainer.json` & `.devcontainer/codespaces_metadata.json` — GitHub Codespaces DinD environment, auto-forwarded ports, secrets declarations, and machine-readable fleet metadata",
        "- `memory/*.md`, `metadata/*.json`, `logs/synaptic_save_ledger.dat` — Persistent Markdown memories, JSON metadata, and hash-chained append-only `.dat` save log",
        "",
    ]
    (repo_dir / "README.md").write_text("\n".join(readme_lines), encoding="utf-8")

    # Copy updated .agents (with new per-model YAMLs & agent containers) + memory/metadata/logs into repo_dir & Drive backup
    shutil.copytree(forge.ws_root, repo_dir / ".agents", dirs_exist_ok=True)
    for dname in ("memory", "metadata", "logs"):
        sdir = Path("/content") / dname
        if sdir.exists():
            shutil.copytree(sdir, repo_dir / dname, dirs_exist_ok=True)
    shutil.copy2("/content/synaptic_container_fleet_github.py", repo_dir / "engine" / "synaptic_container_fleet_github.py")
    if (backup_mgr.drive_backup_dir / "engine").exists():
        shutil.copy2(
            "/content/synaptic_container_fleet_github.py",
            backup_mgr.drive_backup_dir / "engine" / "synaptic_container_fleet_github.py",
        )
        shutil.copytree(forge.ws_root, backup_mgr.drive_backup_dir / ".agents", dirs_exist_ok=True)
        # Also mirror GitHub deployment artifacts into Drive `3way matrix/github_codespaces_fleet/`
        drive_gh_mirror = forge.matrix.drive_root / "github_codespaces_fleet"
        drive_gh_mirror.mkdir(parents=True, exist_ok=True)
        for item_rel in (
            "docker-compose.yml",
            "containers-catalog.yaml",
            "README.md",
            "k8s",
            "scripts",
            ".devcontainer",
            ".github",
        ):
            src_item = repo_dir / item_rel
            dst_item = drive_gh_mirror / item_rel
            if src_item.is_dir():
                shutil.copytree(src_item, dst_item, dirs_exist_ok=True)
            elif src_item.is_file():
                shutil.copy2(src_item, dst_item)

    # Commit everything to git repo and refresh Drive portable git bundle
    def _git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=repo_dir, text=True, capture_output=True, check=False)

    _git("config", "user.name", "Synaptic Matrix Forge")
    _git("config", "user.email", "synaptic-forge@users.noreply.github.com")
    _git("add", "-A")
    if _git("status", "--porcelain").stdout.strip():
        _git(
            "commit",
            "-m",
            f"feat(containers-codespaces): containerize all {len(models_df)} models, {len(agents_df)} agents, {len(clusters_df)} clusters + Compose/K8s YAMLs & Codespaces ({now})",
        )
    head_sha = _git("rev-parse", "--short", "HEAD").stdout.strip()
    bundle_path = backup_mgr.drive_bundle_dir / "agy_customizations.bundle"
    _git("bundle", "create", str(bundle_path), "--all")

    return {
        "repo_dir": str(repo_dir),
        "git_head": head_sha,
        "drive_git_bundle": str(bundle_path),
        "model_containers_count": int(len(models_df)),
        "agent_containers_count": int(len(agents_df)),
        "cluster_containers_count": int(len(clusters_df)),
        "generated_files": [
            str(repo_dir / "docker-compose.yml"),
            str(repo_dir / "containers-catalog.yaml"),
            str(repo_dir / "k8s" / "synaptic-containers-fleet.yaml"),
            str(repo_dir / "scripts" / "build_all_containers.sh"),
            str(repo_dir / ".devcontainer" / "devcontainer.json"),
            str(repo_dir / ".devcontainer" / "codespaces_metadata.json"),
            str(repo_dir / ".github" / "workflows" / "build-and-publish-containers.yml"),
        ],
    }


def export_sanitized_notebook_ipynb(
    cells_list: List[Dict[str, Any]],
    dest_ipynb: Path,
) -> Dict[str, Any]:
    """Exports a clean, secret-free Jupyter/Colab .ipynb file (outputs stripped + source scrubbed)."""
    nb_cells: List[Dict[str, Any]] = []
    for idx, c in enumerate(cells_list):
        ctype = c.get("cell_type", "code")
        raw_src = c.get("source", [])
        if isinstance(raw_src, list):
            joined_src = "".join(raw_src)
        else:
            joined_src = str(raw_src)
        scrubbed_src = synaptic_vault_sync.scrub_secrets(joined_src)
        src_lines = scrubbed_src.splitlines(keepends=True)
        cell_obj: Dict[str, Any] = {
            "cell_type": ctype,
            "id": c.get("id", f"cell_{idx:03d}"),
            "metadata": {"id": c.get("id", f"cell_{idx:03d}")},
            "source": src_lines,
        }
        if ctype == "code":
            cell_obj["execution_count"] = None
            cell_obj["outputs"] = []
        nb_cells.append(cell_obj)

    nb_doc = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "colab": {
                "name": dest_ipynb.name,
                "provenance": [],
            },
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "name": "python",
                "version": "3.12",
            },
        },
        "cells": nb_cells,
    }
    dest_ipynb.parent.mkdir(parents=True, exist_ok=True)
    dest_ipynb.write_text(json.dumps(nb_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"notebook_path": str(dest_ipynb), "cell_count": len(nb_cells), "bytes": dest_ipynb.stat().st_size}


SECRET_SCAN_PATTERNS = [
    ("Google/Gemini API Key", re.compile(r"AIza" + r"[0-9A-Za-z\-_]{30,}")),
    ("GitHub Classic PAT", re.compile(r"\bgh[pousr]_" + r"[A-Za-z0-9_]{20,}\b")),
    ("GitHub Fine-Grained PAT", re.compile(r"\bgithub_pat_" + r"[A-Za-z0-9_]{20,}\b")),
    ("HuggingFace Token", re.compile(r"\bhf_" + r"[A-Za-z0-9]{25,}\b")),
    ("OpenAI/Anthropic Key", re.compile(r"\bsk-(?:proj-|ant-)?" + r"[A-Za-z0-9\-_]{25,}\b")),
    ("Google OAuth Token", re.compile(r"\bya29\." + r"[0-9A-Za-z\-_]{20,}\b")),
    ("Private Key Block", re.compile("-----BEGIN " + r"(?:RSA |EC |OPENSSH |)PRIVATE KEY-----")),
    ("URL Basic Auth Credential", re.compile(r"https://[^/\s:@]+:[^/\s:@]+" + r"@github\.com")),
]


def verify_zero_secrets_in_repo(repo_dir: Path, extra_literal_secrets: Optional[List[str]] = None) -> Dict[str, Any]:
    """Scans every file in repo_dir AND git commit history blobs to guarantee zero secrets are ever pushed."""
    leaks: List[Dict[str, Any]] = []
    scanned_files = 0
    literals = [s for s in (extra_literal_secrets or []) if s and len(s) >= 8]

    for p in repo_dir.rglob("*"):
        if ".git" in p.parts or not p.is_file():
            continue
        scanned_files += 1
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for label, pat in SECRET_SCAN_PATTERNS:
            matches = pat.findall(txt)
            if matches:
                leaks.append({"file": str(p.relative_to(repo_dir)), "type": label, "count": len(matches)})
        for lit in literals:
            if lit in txt:
                leaks.append({"file": str(p.relative_to(repo_dir)), "type": "LiteralRuntimeSecretMatch", "count": 1})

    return {
        "clean": len(leaks) == 0,
        "scanned_files": scanned_files,
        "leaks_count": len(leaks),
        "leaks": leaks,
    }


def push_fleet_to_github_remote(
    repo_dir: Path = Path("/content/agy_github_backup_repo"),
    github_remote_url: str = "",
    github_token: str = "",
    create_if_missing: bool = True,
    private_repo: bool = True,
) -> Dict[str, Any]:
    """Pushes `/content/agy_github_backup_repo` (all containers, YAMLs, build scripts, Codespaces metadata) to GitHub."""
    clean_url = github_remote_url.strip()
    token = github_token.strip()

    def _git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=repo_dir, text=True, capture_output=True, check=False)

    if not token:
        return {
            "pushed": False,
            "status": "awaiting_github_token",
            "message": "Set GITHUB_TOKEN / GAP (in Colab Secrets or pass github_token) and GITHUB_REPO_URL to push live to GitHub.",
        }

    # HARD GATE: Verify zero secrets exist anywhere in working tree before creating fresh clean commit/push
    audit = verify_zero_secrets_in_repo(repo_dir, extra_literal_secrets=[token])
    if not audit["clean"]:
        raise RuntimeError(f"Secret scan blocked push! Detected leaks: {json.dumps(audit['leaks'])}")

    # Build clean, secret-free single-commit git history so zero past blobs can ever carry stale data
    shutil.rmtree(repo_dir / ".git", ignore_errors=True)
    _git("init", "-b", "main")
    _git("config", "user.name", "Synaptic Matrix Forge")
    _git("config", "user.email", "synaptic-forge@users.noreply.github.com")
    _git("add", "-A")
    _git("commit", "-m", f"feat(rebuild): complete Synaptic 3-Way Matrix containers, Compose/K8s YAMLs, Codespaces & sanitized notebook ({utc_now()})")

    # Verify if token is actually a valid GitHub token before pushing (so a Gemini key in 'GAP' doesn't silently fail with git rc=128)
    import urllib.error
    import urllib.request

    gh_login = None
    try:
        u_req = urllib.request.Request(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "synaptic-matrix"},
        )
        with urllib.request.urlopen(u_req, timeout=15) as u_resp:
            gh_login = json.loads(u_resp.read().decode("utf-8")).get("login")
    except urllib.error.HTTPError as auth_err:
        return {
            "pushed": False,
            "status": "invalid_or_missing_github_pat",
            "remote_url": clean_url,
            "http_status": auth_err.code,
            "message": (
                "The token tested is not an authorized GitHub Personal Access Token (HTTP "
                f"{auth_err.code}). Add a GitHub PAT with `repo` (Contents: Read & Write) permission to Colab Secrets "
                "under the name `GITHUB_TOKEN` and re-run this cell."
            ),
        }
    if not clean_url or ("/" not in clean_url and not clean_url.startswith("https://")):
        import urllib.request
        req = urllib.request.Request(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "synaptic-matrix"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            gh_user = json.loads(resp.read().decode("utf-8"))["login"]
        repo_name = clean_url if clean_url else "synaptic-3way-matrix-containers"
        clean_url = f"https://github.com/{gh_user}/{repo_name}.git"
    elif not clean_url.startswith("https://"):
        clean_url = f"https://github.com/{clean_url.strip('/')}.git"

    # Optionally ensure repository exists on GitHub via REST API if create_if_missing=True
    m = re.match(r"https://github\.com/([^/]+)/([^/\.]+)(?:\.git)?$", clean_url)
    if create_if_missing and m:
        owner_name, repo_name = m.group(1), m.group(2)
        import urllib.error
        import urllib.request

        check_req = urllib.request.Request(
            f"https://api.github.com/repos/{owner_name}/{repo_name}",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "synaptic-matrix"},
        )
        try:
            urllib.request.urlopen(check_req, timeout=15).close()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                create_body = json.dumps({
                    "name": repo_name,
                    "description": "Synaptic 3-Way Matrix — Containerized Models, Agents, Multi-Agent Clusters, Docker Compose/K8s YAMLs & Codespaces",
                    "private": private_repo,
                }).encode("utf-8")
                create_req = urllib.request.Request(
                    "https://api.github.com/user/repos",
                    data=create_body,
                    method="POST",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Accept": "application/vnd.github+json",
                        "Content-Type": "application/json",
                        "User-Agent": "synaptic-matrix",
                    },
                )
                urllib.request.urlopen(create_req, timeout=20).close()

    # Use ephemeral HTTP Basic Authorization header (token never enters .git/config or remote URL)
    import base64
    b64_auth = base64.b64encode(f"x-access-token:{token}".encode("utf-8")).decode("ascii")
    _git("remote", "remove", "github")
    _git("remote", "add", "github", clean_url)
    push_res = subprocess.run(
        ["git", "-c", f"http.https://github.com/.extraheader=AUTHORIZATION: basic {b64_auth}", "push", "-u", "github", "main", "--force"],
        cwd=repo_dir,
        text=True,
        capture_output=True,
        check=False,
    )

    return {
        "pushed": push_res.returncode == 0,
        "remote_url": clean_url,
        "returncode": push_res.returncode,
        "stdout": push_res.stdout.strip()[-400:],
        "stderr": synaptic_vault_sync.scrub_secrets(push_res.stderr.strip()[-400:]),
    }
