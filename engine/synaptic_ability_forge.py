"""Interactive Ability Forge & Persistent Model / Agent-Cluster Container Engine for 3-Way Matrix."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
from typing import Any

import duckdb
import pandas as pd

from drive_skills_etl import ALL_CATEGORIES, ChunkRecord, scrub_secrets
from synaptic_matrix_brain import PersistentSynapticMatrix, VectorizationEngine


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return s or "unnamed-entity"


CORE_ABILITIES: list[dict[str, Any]] = [
    {
        "ability_id": "skill_creation",
        "display_name": "Autonomous & Interactive Skill Creation",
        "domain": "skills",
        "enabled": 1,
        "scope": "workspace+drive+matrix",
        "handler_path": "/content/.agents/skills/skill-creator/SKILL.md",
        "description": "Create, validate, vectorize, and persist Antigravity & Gemini SKILL.md packages with scripts and references.",
    },
    {
        "ability_id": "knowledge_synthesis",
        "display_name": "Structured Knowledge Ingestion & Synthesis",
        "domain": "knowledge",
        "enabled": 1,
        "scope": "workspace+drive+matrix",
        "handler_path": "/content/.agents/knowledge",
        "description": "Author and index domain knowledge cards into 3-plane Raw, Vector, and DuckDB/SQLite Metadata stores.",
    },
    {
        "ability_id": "tool_engineering",
        "display_name": "Executable Tool & Function Declaration Forge",
        "domain": "tools",
        "enabled": 1,
        "scope": "workspace+drive+matrix",
        "handler_path": "/content/.agents/tools",
        "description": "Generate Gemini JSON Schema function declarations paired with executable Python runtime handlers.",
    },
    {
        "ability_id": "extension_packaging",
        "display_name": "Antigravity Plugin & Extension Packaging",
        "domain": "mcp",
        "enabled": 1,
        "scope": "workspace+global+drive",
        "handler_path": "/content/.agents/plugins",
        "description": "Bundle skills, AGENTS.md rules, hooks.json, and mcp_config.json into validated Antigravity plugins/extensions.",
    },
    {
        "ability_id": "agent_spawning",
        "display_name": "Specialized Agent & Subagent Factory",
        "domain": "agents",
        "enabled": 1,
        "scope": "workspace+drive+matrix",
        "handler_path": "/content/.agents/agents",
        "description": "Define autonomous agents with role prompts, bound skills, MCP servers, toolsets, and model routing policies.",
    },
    {
        "ability_id": "model_registry_routing",
        "display_name": "Multi-Tier Model Registry & Fallback Routing",
        "domain": "models",
        "enabled": 1,
        "scope": "workspace+drive+matrix",
        "handler_path": "/content/.agents/models",
        "description": "Manage Gemini 4 (Carbon, Neon, Helium, Hydrogen), Embedding 2, Live/Omni, PyTorch Brain, and Local LoRA models.",
    },
    {
        "ability_id": "model_containerization",
        "display_name": "Isolated Model Container Lifecycle",
        "domain": "models",
        "enabled": 1,
        "scope": "containers+drive+matrix",
        "handler_path": "/content/.agents/containers/models",
        "description": "Build and persist Dockerfile, entrypoint, healthcheck, resource limits, and metadata for every model container.",
    },
    {
        "ability_id": "agent_cluster_containers",
        "display_name": "Containerized Multi-Agent Cluster Topologies",
        "domain": "clusters",
        "enabled": 1,
        "scope": "containers+drive+matrix",
        "handler_path": "/content/.agents/containers/clusters",
        "description": "Compose multi-agent cluster containers (docker-compose.cluster.yml + MCP bus + shared 3way matrix volumes).",
    },
    {
        "ability_id": "self_healing_neural_loop",
        "display_name": "PyTorch Self-Healing & Drift Repair Loop",
        "domain": "automation",
        "enabled": 1,
        "scope": "neural+drive+matrix",
        "handler_path": "/content/synaptic_matrix_brain.py",
        "description": "Continuously train SynapticSelfHealingNet to enrich cross-domain tags, detect anomalies, and score health.",
    },
    {
        "ability_id": "curriculum_fine_tuning",
        "display_name": "Active Teaching Syllabus & Curriculum SFT Export",
        "domain": "class",
        "enabled": 1,
        "scope": "datasets+drive+matrix",
        "handler_path": "/content/3way_matrix_local/datasets",
        "description": "Rank high-utility teaching anchors and export Gemini SFT & HuggingFace/Gemma messages JSONL datasets.",
    },
]


DEFAULT_MODEL_CONTAINERS: list[dict[str, Any]] = [
    {
        "container_id": "ctr-model-gemini-4-carbon",
        "model_id": "gemini-4-carbon",
        "display_name": "Gemini 4 Carbon Frontier Reasoning Container",
        "provider": "google-genai",
        "modality": "text,code,image,audio,video,pdf",
        "context_window": 1000000,
        "thinking_levels": ["low", "medium", "high", "xhigh"],
        "base_image": "python:3.12-slim",
        "port": 9101,
        "gpu_required": 0,
        "cpu_limit": "2.0",
        "memory_limit": "2g",
        "fallback_model_id": "gemini-4-neon",
        "api_mode": "interactions.create",
        "status": "ready",
        "metadata": {
            "role": "complex_architecture_security_and_deep_reasoning",
            "sdk": "google-genai>=3.12.0",
            "secret_env": "GEMINI_API_KEY",
        },
    },
    {
        "container_id": "ctr-model-gemini-4-neon",
        "model_id": "gemini-4-neon",
        "display_name": "Gemini 4 Neon Flagship Fast-Reasoning Container",
        "provider": "google-genai",
        "modality": "text,code,image,audio,video,pdf",
        "context_window": 1000000,
        "thinking_levels": ["low", "medium", "high", "xhigh"],
        "base_image": "python:3.12-slim",
        "port": 9102,
        "gpu_required": 0,
        "cpu_limit": "2.0",
        "memory_limit": "2g",
        "fallback_model_id": "gemini-helium",
        "api_mode": "interactions.create",
        "status": "ready",
        "metadata": {
            "role": "planner_and_agentic_engineering",
            "sdk": "google-genai>=3.12.0",
            "secret_env": "GEMINI_API_KEY",
        },
    },
    {
        "container_id": "ctr-model-gemini-helium",
        "model_id": "gemini-helium",
        "display_name": "Gemini Helium High-Velocity Subagent Container",
        "provider": "google-genai",
        "modality": "text,code,image,audio,video,pdf",
        "context_window": 1000000,
        "thinking_levels": ["low", "medium", "high"],
        "base_image": "python:3.12-slim",
        "port": 9103,
        "gpu_required": 0,
        "cpu_limit": "2.0",
        "memory_limit": "2g",
        "fallback_model_id": "gemini-4-hydrogen",
        "api_mode": "interactions.create",
        "status": "ready",
        "metadata": {
            "role": "parallel_subagents_and_code_execution",
            "sdk": "google-genai>=3.12.0",
            "tools": ["code_execution", "function_calling", "mcp"],
        },
    },
    {
        "container_id": "ctr-model-gemini-4-hydrogen",
        "model_id": "gemini-4-hydrogen",
        "display_name": "Gemini 4 Hydrogen Universal Executor Container",
        "provider": "google-genai",
        "modality": "text,code,image",
        "context_window": 1000000,
        "thinking_levels": ["low", "medium"],
        "base_image": "python:3.12-slim",
        "port": 9104,
        "gpu_required": 0,
        "cpu_limit": "1.0",
        "memory_limit": "1g",
        "fallback_model_id": "local-lora-sft-adapter",
        "api_mode": "interactions.create",
        "status": "ready",
        "metadata": {
            "role": "low_latency_executor_and_starter_tier",
            "sdk": "google-genai>=3.12.0",
        },
    },
    {
        "container_id": "ctr-model-hybrid-embeddings",
        "model_id": "gemini-embedding-2+all-MiniLM-L6-v2",
        "display_name": "Dual-Space Semantic Vectorizer Container",
        "provider": "hybrid-google-genai+sentence-transformers",
        "modality": "text,image,audio,video,pdf",
        "context_window": 8192,
        "thinking_levels": [],
        "base_image": "pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime",
        "port": 9105,
        "gpu_required": 0,
        "cpu_limit": "4.0",
        "memory_limit": "4g",
        "fallback_model_id": "all-MiniLM-L6-v2",
        "api_mode": "models.embed_content+local_encode",
        "status": "active",
        "metadata": {
            "spaces": ["local_minilm_l6_v2_384d", "gemini_embedding_2_768d"],
            "mrl_dimensions": [384, 768, 1536, 3072],
            "space_isolation_enforced": True,
        },
    },
    {
        "container_id": "ctr-model-gemini-live-omni",
        "model_id": "gemini-live-1+gemini-omni-flash",
        "display_name": "Multimodal Live Duplex & Omni Media Container",
        "provider": "google-genai",
        "modality": "realtime_audio,realtime_video,tts,music,image_gen",
        "context_window": 128000,
        "thinking_levels": ["low", "medium"],
        "base_image": "python:3.12-slim",
        "port": 9106,
        "gpu_required": 0,
        "cpu_limit": "2.0",
        "memory_limit": "4g",
        "fallback_model_id": "gemini-helium",
        "api_mode": "interactions.connect_webrtc_ws",
        "status": "ready",
        "metadata": {
            "companion_models": ["gemini-live-duplex-1", "nano-banana-3", "lyria-4", "genie-4"],
            "transports": ["webrtc", "websocket"],
        },
    },
    {
        "container_id": "ctr-model-synaptic-brain-net",
        "model_id": "synaptic-self-healing-net-v1",
        "display_name": "PyTorch SynapticSelfHealingNet Neural Brain Container",
        "provider": "local-pytorch",
        "modality": "vector+metadata_fusion",
        "context_window": 399,
        "thinking_levels": ["denoising_autoencoder", "multi_head_critic"],
        "base_image": "pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime",
        "port": 9107,
        "gpu_required": 0,
        "cpu_limit": "4.0",
        "memory_limit": "4g",
        "fallback_model_id": "synaptic-self-healing-net-v1",
        "api_mode": "torch_local_inference_and_online_train",
        "status": "active",
        "metadata": {
            "checkpoint": "/content/drive/MyDrive/3way matrix/neural/self_healing_brain.pt",
            "heads": ["recon_head", "taxonomy_head", "health_head", "teaching_head"],
            "latent_dim": 128,
        },
    },
    {
        "container_id": "ctr-model-local-lora-sft",
        "model_id": "local-lora-sft-adapter",
        "display_name": "Air-Gapped Local GPU LoRA SFT & Inference Container",
        "provider": "local-transformers-peft",
        "modality": "text,code",
        "context_window": 32768,
        "thinking_levels": ["instruct"],
        "base_image": "pytorch/pytorch:2.5.1-cuda12.4-cudnn9-devel",
        "port": 9108,
        "gpu_required": 1,
        "cpu_limit": "4.0",
        "memory_limit": "16g",
        "fallback_model_id": "synaptic-self-healing-net-v1",
        "api_mode": "messages_chat_sft",
        "status": "ready",
        "metadata": {
            "training_dataset": "/content/drive/MyDrive/3way matrix/datasets/curriculum_messages_sft_train.jsonl",
            "compatible_bases": ["google/gemma-3-4b-it", "Qwen/Qwen2.5-Coder-7B-Instruct"],
            "zero_api_quota": True,
        },
    },
]


DEFAULT_CLUSTER_CONTAINERS: list[dict[str, Any]] = [
    {
        "cluster_id": "cluster-antigravity-orchestrator",
        "display_name": "Antigravity Planner-Executor-Verifier Cluster",
        "topology": "hierarchical-planner-fanout",
        "coordinator_model_container": "ctr-model-gemini-4-neon",
        "worker_model_containers": [
            "ctr-model-gemini-helium",
            "ctr-model-gemini-4-hydrogen",
            "ctr-model-gemini-4-carbon",
        ],
        "agents_roster": [
            {"name": "architect-planner", "role": "Strategic Decomposition", "model": "gemini-4-neon"},
            {"name": "code-executor-1", "role": "Implementation & Tool Calls", "model": "gemini-helium"},
            {"name": "code-executor-2", "role": "Tests & Verification", "model": "gemini-4-hydrogen"},
            {"name": "security-auditor", "role": "Deep Review & Safety Gate", "model": "gemini-4-carbon"},
        ],
        "mcp_endpoints": ["https://gemini-api-docs-mcp.dev", "https://colaboratory.googleapis.com/mcp"],
        "mounted_volumes": ["/content/drive/MyDrive/3way matrix:/matrix:rw", "/content/.agents:/workspace/.agents:rw"],
        "network_bus": "synaptic_mesh_net",
        "replicas": 4,
        "status": "active",
        "metadata": {
            "auto_compaction_tokens": 135000,
            "state_persistence": "matrix_metadata.sqlite",
        },
    },
    {
        "cluster_id": "cluster-synaptic-3way-self-healing",
        "display_name": "3-Way Matrix ETL, Self-Healing & Teaching Cluster",
        "topology": "closed-loop-ring",
        "coordinator_model_container": "ctr-model-synaptic-brain-net",
        "worker_model_containers": [
            "ctr-model-hybrid-embeddings",
            "ctr-model-gemini-helium",
            "ctr-model-local-lora-sft",
        ],
        "agents_roster": [
            {"name": "vault-extractor", "role": "Incremental SHA-256 Drive Ingestion", "model": "local-etl"},
            {"name": "parallel-vectorizer", "role": "Space-Isolated L2 Embedding Sync", "model": "all-MiniLM-L6-v2"},
            {"name": "neural-healer", "role": "Denoising Anomaly & Taxonomy Repair", "model": "synaptic-self-healing-net-v1"},
            {"name": "curriculum-teacher", "role": "Syllabus Gap Drill & SFT Dataset Builder", "model": "gemini-helium"},
        ],
        "mcp_endpoints": ["https://gemini-api-docs-mcp.dev"],
        "mounted_volumes": ["/content/drive/MyDrive/3way matrix:/matrix:rw"],
        "network_bus": "synaptic_mesh_net",
        "replicas": 4,
        "status": "active",
        "metadata": {
            "feedback_method": "record_teaching_feedback_ema",
            "planes": ["raw", "vectors", "metadata"],
        },
    },
    {
        "cluster_id": "cluster-qenta-multimodal-directors",
        "display_name": "QENTA Synaptic Multimodal Director & Managers Cluster",
        "topology": "dual-bus-multiplexed-directors",
        "coordinator_model_container": "ctr-model-gemini-4-carbon",
        "worker_model_containers": [
            "ctr-model-gemini-live-omni",
            "ctr-model-gemini-helium",
            "ctr-model-local-lora-sft",
        ],
        "agents_roster": [
            {"name": "executive-director", "role": "Cross-Domain Arbitration", "model": "gemini-4-carbon"},
            {"name": "code-sdk-manager", "role": "SDK & PowerShell/Python Synthesis", "model": "gemini-helium"},
            {"name": "voice-vision-manager", "role": "Live WebRTC Audio/Video & Vision", "model": "gemini-live-1"},
            {"name": "media-creation-manager", "role": "Video, Image & Audio Generation", "model": "gemini-omni-flash"},
            {"name": "cybersecurity-director", "role": "Secret Scrubbing & Policy Guard", "model": "gemini-4-carbon"},
        ],
        "mcp_endpoints": ["synaptic_dual_bus://router:8082", "https://gemini-api-docs-mcp.dev"],
        "mounted_volumes": ["/content/drive/MyDrive/3way matrix:/matrix:rw"],
        "network_bus": "synaptic_dual_bus",
        "replicas": 5,
        "status": "active",
        "metadata": {
            "origin": "QENTA-PRIME Project Sources/mcp_synaptic_kernel_config.json",
            "routing_mode": "SYNAPTIC_MULTIPLEXED",
        },
    },
    {
        "cluster_id": "cluster-skill-and-extension-forge",
        "display_name": "Autonomous Skill, Tool & Extension Forge Cluster",
        "topology": "staged-pipeline",
        "coordinator_model_container": "ctr-model-gemini-4-neon",
        "worker_model_containers": [
            "ctr-model-gemini-helium",
            "ctr-model-hybrid-embeddings",
            "ctr-model-synaptic-brain-net",
        ],
        "agents_roster": [
            {"name": "skill-architect", "role": "YAML Frontmatter & Progressive Disclosure Design", "model": "gemini-4-neon"},
            {"name": "tool-scripter", "role": "Executable Scripts & JSON Function Schemas", "model": "gemini-helium"},
            {"name": "plugin-validator", "role": "agy plugin validate & Hook Root Verification", "model": "gemini-helium"},
            {"name": "matrix-registrar", "role": "SQLite + Parquet + Vector Persistence", "model": "synaptic-self-healing-net-v1"},
        ],
        "mcp_endpoints": ["https://gemini-api-docs-mcp.dev"],
        "mounted_volumes": ["/content/.agents:/workspace/.agents:rw", "/content/drive/MyDrive/3way matrix:/matrix:rw"],
        "network_bus": "synaptic_mesh_net",
        "replicas": 4,
        "status": "active",
        "metadata": {
            "validates_with": "agy plugin validate",
            "auto_embeds_on_create": True,
        },
    },
    {
        "cluster_id": "cluster-remote-colab-compute-pool",
        "display_name": "Remote Sandbox & Colab GPU Compute Cluster",
        "topology": "elastic-worker-pool",
        "coordinator_model_container": "ctr-model-gemini-4-neon",
        "worker_model_containers": [
            "ctr-model-gemini-helium",
            "ctr-model-local-lora-sft",
        ],
        "agents_roster": [
            {"name": "managed-remote-sandbox", "role": "Isolated Linux Sandbox Execution", "model": "antigravity-preview-09-2026"},
            {"name": "colab-mcp-kernel-runner", "role": "External Hosted Colab MCP execute_code", "model": "gemini-helium"},
            {"name": "gpu-trainer-worker", "role": "PyTorch & LoRA Fine-Tuning Jobs", "model": "local-lora-sft-adapter"},
        ],
        "mcp_endpoints": ["https://colaboratory.googleapis.com/mcp"],
        "mounted_volumes": ["/content/drive/MyDrive/3way matrix:/matrix:rw"],
        "network_bus": "colab_compute_bus",
        "replicas": 3,
        "status": "active",
        "metadata": {
            "supports_stateful_chaining": "previous_interaction_id",
        },
    },
]


class SynapticAbilityForge:
    """Creates, containerizes, validates, and persists all abilities, skills, extensions, models, and agent clusters."""

    def __init__(
        self,
        matrix: PersistentSynapticMatrix,
        vectorizer: VectorizationEngine,
        workspace_agents_root: str | Path = "/content/.agents",
    ) -> None:
        self.matrix = matrix
        self.vectorizer = vectorizer
        self.ws_root = Path(workspace_agents_root)
        self.drive_forge_root = (
            (self.matrix.drive_root / "forge") if self.matrix.drive_root else None
        )
        self.local_forge_root = self.matrix.local_root / "forge"

        for sub in (
            "skills",
            "knowledge",
            "tools",
            "plugins",
            "rules",
            "agents",
            "models",
            "containers/models",
            "containers/clusters",
        ):
            (self.ws_root / sub).mkdir(parents=True, exist_ok=True)
            (self.local_forge_root / sub).mkdir(parents=True, exist_ok=True)

        self._init_forge_tables()

    def _init_forge_tables(self) -> None:
        with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS abilities_registry (
                    ability_id TEXT PRIMARY KEY,
                    display_name TEXT,
                    domain TEXT,
                    enabled INTEGER DEFAULT 1,
                    scope TEXT,
                    handler_path TEXT,
                    description TEXT,
                    metadata_json TEXT,
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS forged_entities (
                    entity_id TEXT PRIMARY KEY,
                    entity_type TEXT,
                    slug TEXT,
                    title TEXT,
                    primary_category TEXT,
                    categories_json TEXT,
                    platform TEXT,
                    workspace_path TEXT,
                    drive_path TEXT,
                    chunk_uid TEXT,
                    sha256 TEXT,
                    status TEXT,
                    metadata_json TEXT,
                    created_at TEXT,
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS model_containers (
                    container_id TEXT PRIMARY KEY,
                    model_id TEXT,
                    display_name TEXT,
                    provider TEXT,
                    modality TEXT,
                    context_window INTEGER,
                    thinking_levels_json TEXT,
                    base_image TEXT,
                    port INTEGER,
                    gpu_required INTEGER,
                    cpu_limit TEXT,
                    memory_limit TEXT,
                    fallback_model_id TEXT,
                    api_mode TEXT,
                    dockerfile_path TEXT,
                    manifest_path TEXT,
                    status TEXT,
                    metadata_json TEXT,
                    created_at TEXT,
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS agent_cluster_containers (
                    cluster_id TEXT PRIMARY KEY,
                    display_name TEXT,
                    topology TEXT,
                    coordinator_model_container TEXT,
                    worker_containers_json TEXT,
                    agents_roster_json TEXT,
                    mcp_endpoints_json TEXT,
                    mounted_volumes_json TEXT,
                    network_bus TEXT,
                    replicas INTEGER,
                    compose_path TEXT,
                    manifest_path TEXT,
                    status TEXT,
                    metadata_json TEXT,
                    created_at TEXT,
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS cluster_dispatch_log (
                    dispatch_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cluster_id TEXT,
                    task_prompt TEXT,
                    routed_agents_json TEXT,
                    selected_models_json TEXT,
                    retrieved_anchors_json TEXT,
                    status TEXT,
                    created_at TEXT
                );
                """
            )

    def _mirror_to_forge_stores(self, rel_under_agents: str, content: str) -> tuple[Path, str]:
        ws_file = self.ws_root / rel_under_agents
        ws_file.parent.mkdir(parents=True, exist_ok=True)
        ws_file.write_text(content, encoding="utf-8")

        loc_file = self.local_forge_root / rel_under_agents
        loc_file.parent.mkdir(parents=True, exist_ok=True)
        loc_file.write_text(content, encoding="utf-8")

        drive_str = ""
        if self.drive_forge_root and self.matrix.drive_root and self.matrix.drive_root.parent.exists():
            drv_file = self.drive_forge_root / rel_under_agents
            drv_file.parent.mkdir(parents=True, exist_ok=True)
            drv_file.write_text(content, encoding="utf-8")
            drive_str = str(drv_file)

        return ws_file, drive_str

    def _export_forge_parquets_and_sync(self) -> None:
        with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:
            for tbl in (
                "abilities_registry",
                "forged_entities",
                "model_containers",
                "agent_cluster_containers",
                "cluster_dispatch_log",
            ):
                df = pd.read_sql_query(f"SELECT * FROM {tbl}", conn)
                pq_local = self.matrix.local_root / "metadata" / f"{tbl}.parquet"
                df.to_parquet(pq_local, index=False)
                if self.matrix.drive_root and self.matrix.drive_root.parent.exists():
                    pq_drive = self.matrix.drive_root / "metadata" / f"{tbl}.parquet"
                    pq_drive.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(pq_local, pq_drive)

        if self.matrix.drive_root and self.matrix.drive_root.parent.exists():
            shutil.copy2(
                self.matrix.sqlite_path,
                self.matrix.drive_root / "metadata" / "matrix_metadata.sqlite",
            )

    def _ingest_into_parallel_planes(
        self,
        title: str,
        heading: str,
        rel_path: str,
        abs_path: str,
        ext: str,
        platform: str,
        primary_category: str,
        all_categories: list[str],
        raw_text: str,
        user_prompt: str,
        assistant_reply: str,
        retrain_epochs: int = 8,
    ) -> str:
        clean_raw = scrub_secrets(raw_text)
        c_hash = hashlib.sha256(f"{rel_path}::{clean_raw}".encode("utf-8")).hexdigest()
        c_uid = f"chk_{c_hash[:16]}"
        asset_id = f"{primary_category}_{c_hash[:12]}"
        has_fm = int(clean_raw.startswith("---"))
        json_ok = 1
        if ext == ".json":
            try:
                json.loads(clean_raw)
            except Exception:
                json_ok = 0

        rec = ChunkRecord(
            chunk_uid=c_uid,
            asset_id=asset_id,
            chunk_index=1,
            title=title,
            heading=heading,
            rel_path=rel_path,
            abs_path=abs_path,
            ext=ext,
            platform=platform,
            primary_category=primary_category,
            all_categories=sorted(set(all_categories)),
            raw_text=clean_raw,
            user_prompt=user_prompt,
            assistant_reply=assistant_reply,
            char_count=len(clean_raw),
            est_tokens=max(1, len(clean_raw) // 4),
            code_ratio=0.5 if ext in {".py", ".json", ".yml", ".yaml", ".sh"} else 0.2,
            heading_depth=2,
            has_frontmatter=has_fm,
            json_valid=json_ok,
            has_dead_win_path=0,
            sha256=c_hash,
        )
        one_df = pd.DataFrame([rec.__dict__])
        self.matrix.append_and_rebuild(
            chunks_df=one_df,
            vectorizer=self.vectorizer,
            epochs=retrain_epochs,
            lr=1e-3,
            sync_drive=False,
        )
        return c_uid

    def enable_all_abilities(self) -> pd.DataFrame:
        now = _utc_now()
        with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:
            for ab in CORE_ABILITIES:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO abilities_registry
                    (ability_id, display_name, domain, enabled, scope, handler_path, description, metadata_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ab["ability_id"],
                        ab["display_name"],
                        ab["domain"],
                        1,
                        ab["scope"],
                        ab["handler_path"],
                        ab["description"],
                        json.dumps({"auto_persist": True, "vector_indexed": True}),
                        now,
                    ),
                )
            conn.commit()
            df = pd.read_sql_query("SELECT * FROM abilities_registry ORDER BY ability_id", conn)
        self._export_forge_parquets_and_sync()
        return df

    def set_ability_state(self, ability_id: str, enabled: bool) -> None:
        with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:
            conn.execute(
                "UPDATE abilities_registry SET enabled = ?, updated_at = ? WHERE ability_id = ?",
                (int(enabled), _utc_now(), ability_id),
            )
            conn.commit()
        self._export_forge_parquets_and_sync()

    def create_entity(
        self,
        entity_type: str,
        name: str,
        description: str,
        body: str,
        primary_category: str = "skills",
        extra_categories: list[str] | None = None,
        platform: str = "gemini+antigravity",
        metadata: dict[str, Any] | None = None,
        helper_script: str = "",
        ingest_matrix: bool = True,
    ) -> dict[str, Any]:
        """Create a spec-compliant skill, knowledge doc, tool, extension/plugin, agent, or model spec & persist all metadata."""
        etype = entity_type.strip().lower()
        slug = _slugify(name)
        now = _utc_now()
        cats = sorted(set([primary_category] + (extra_categories or [])))
        meta_obj = {
            "entity_type": etype,
            "slug": slug,
            "description": description,
            "platform": platform,
            "categories": cats,
            "created_at": now,
            **(metadata or {}),
        }

        if etype == "skill":
            rel = f"skills/{slug}/SKILL.md"
            full_doc = (
                f"---\nname: {slug}\ndescription: >-\n  {description.strip()}\n---\n\n"
                f"# {name.strip()}\n\n{body.strip()}\n"
            )
            ws_file, drive_str = self._mirror_to_forge_stores(rel, full_doc)
            if helper_script.strip():
                self._mirror_to_forge_stores(f"skills/{slug}/scripts/run_helper.py", helper_script)
            ext = ".md"
            cat = "skills"

        elif etype == "knowledge":
            rel = f"knowledge/{slug}.md"
            full_doc = (
                f"---\nname: {slug}\ndescription: >-\n  {description.strip()}\n"
                f"categories: {json.dumps(cats)}\n---\n\n# {name.strip()}\n\n{body.strip()}\n"
            )
            ws_file, drive_str = self._mirror_to_forge_stores(rel, full_doc)
            ext = ".md"
            cat = "knowledge"

        elif etype == "tool":
            rel = f"tools/{slug}.json"
            try:
                parsed_schema = json.loads(body) if body.strip().startswith("{") else None
            except Exception:
                parsed_schema = None
            tool_spec = parsed_schema or {
                "name": slug.replace("-", "_"),
                "description": description.strip(),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Input payload for the tool"},
                        "options": {"type": "object", "description": "Optional execution flags"},
                    },
                    "required": ["query"],
                },
                "implementation_notes": body.strip(),
            }
            full_doc = json.dumps(tool_spec, indent=2, ensure_ascii=False)
            ws_file, drive_str = self._mirror_to_forge_stores(rel, full_doc)
            py_impl = helper_script.strip() or (
                f'"""Executable handler for tool {slug}."""\n\n'
                f"def {slug.replace('-', '_')}(query: str, options: dict | None = None) -> dict:\n"
                f"    return {{'tool': '{slug}', 'query': query, 'status': 'ok', 'options': options or {{}}}}\n"
            )
            self._mirror_to_forge_stores(f"tools/{slug}_handler.py", py_impl)
            ext = ".json"
            cat = "tools"

        elif etype in ("extension", "plugin"):
            etype = "extension"
            rel = f"plugins/{slug}/plugin.json"
            short_name = slug[:12].strip("-") or slug
            plugin_manifest = {
                "name": short_name,
                "version": (metadata or {}).get("version", "1.0.0"),
                "author": {"name": "Synaptic 3-Way Matrix Forge"},
                **(
                    {"homepage": metadata["homepage"]}
                    if metadata and metadata.get("homepage", "").startswith("https://")
                    else {}
                ),
            }
            full_doc = json.dumps(plugin_manifest, indent=2)
            ws_file, drive_str = self._mirror_to_forge_stores(rel, full_doc)
            # Bundle rules/AGENTS.md, mcp_config.json, hooks.json at plugin root, and an embedded skill
            rules_md = f"# {name.strip()} Extension Rules\n\n{description.strip()}\n\n{body.strip()}\n"
            self._mirror_to_forge_stores(f"plugins/{slug}/rules/AGENTS.md", rules_md)
            mcp_cfg = (metadata or {}).get(
                "mcp_config",
                {
                    "mcpServers": {
                        "docs": {"url": "https://gemini-api-docs-mcp.dev"},
                        "colab": {"url": "https://colaboratory.googleapis.com/mcp"},
                    }
                },
            )
            self._mirror_to_forge_stores(
                f"plugins/{slug}/mcp_config.json", json.dumps(mcp_cfg, indent=2)
            )
            self._mirror_to_forge_stores(
                f"plugins/{slug}/skills/{slug}-skill/SKILL.md",
                f"---\nname: {slug}-skill\ndescription: >-\n  {description.strip()}\n---\n\n# {name.strip()}\n\n{body.strip()}\n",
            )
            ext = ".json"
            cat = primary_category if primary_category in ALL_CATEGORIES else "mcp"

        elif etype == "agent":
            rel = f"agents/{slug}.json"
            agent_spec = {
                "agent_id": slug,
                "display_name": name.strip(),
                "description": description.strip(),
                "model": (metadata or {}).get("model", "gemini-4-neon"),
                "fallback_model": (metadata or {}).get("fallback_model", "gemini-helium"),
                "system_instruction": body.strip(),
                "skills": (metadata or {}).get("skills", ["skill-creator"]),
                "mcp_servers": (metadata or {}).get("mcp_servers", ["geminiDocs", "colab"]),
                "memory_store": "/content/drive/MyDrive/3way matrix",
            }
            full_doc = json.dumps(agent_spec, indent=2, ensure_ascii=False)
            ws_file, drive_str = self._mirror_to_forge_stores(rel, full_doc)
            ext = ".json"
            cat = "agents"

        elif etype == "model":
            rel = f"models/{slug}.json"
            model_spec = {
                "model_id": slug,
                "display_name": name.strip(),
                "description": description.strip(),
                "provider": (metadata or {}).get("provider", "google-genai"),
                "api_mode": (metadata or {}).get("api_mode", "interactions.create"),
                "context_window": (metadata or {}).get("context_window", 1000000),
                "routing_notes": body.strip(),
            }
            full_doc = json.dumps(model_spec, indent=2, ensure_ascii=False)
            ws_file, drive_str = self._mirror_to_forge_stores(rel, full_doc)
            ext = ".json"
            cat = "models"
        else:
            raise ValueError(f"Unsupported entity_type: {entity_type}")

        cats = sorted(set([cat] + cats))
        sha = hashlib.sha256(full_doc.encode("utf-8")).hexdigest()
        entity_id = f"{etype}:{slug}"

        chunk_uid = ""
        if ingest_matrix:
            chunk_uid = self._ingest_into_parallel_planes(
                title=name.strip(),
                heading=f"{etype.upper()} :: {slug}",
                rel_path=f".agents/{rel}",
                abs_path=str(ws_file),
                ext=ext,
                platform=platform,
                primary_category=cat,
                all_categories=cats,
                raw_text=full_doc,
                user_prompt=f"Define and apply the {platform} {etype} `{slug}` ({description.strip()}).",
                assistant_reply=full_doc,
                retrain_epochs=6,
            )

        with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO forged_entities
                (entity_id, entity_type, slug, title, primary_category, categories_json, platform,
                 workspace_path, drive_path, chunk_uid, sha256, status, metadata_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entity_id,
                    etype,
                    slug,
                    name.strip(),
                    cat,
                    json.dumps(cats),
                    platform,
                    str(ws_file),
                    drive_str,
                    chunk_uid,
                    sha,
                    "active",
                    json.dumps(meta_obj, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            conn.commit()

        self._export_forge_parquets_and_sync()
        return {
            "entity_id": entity_id,
            "entity_type": etype,
            "slug": slug,
            "workspace_path": str(ws_file),
            "drive_path": drive_str,
            "chunk_uid": chunk_uid,
        }

    def create_model_container(
        self, spec: dict[str, Any], ingest_matrix: bool = True
    ) -> dict[str, Any]:
        """Create a complete containerized model runtime bundle (Dockerfile + gateway + manifest) and persist metadata."""
        now = _utc_now()
        cid = _slugify(spec["container_id"])
        model_id = spec["model_id"]
        port = int(spec.get("port", 9100))
        base_image = spec.get("base_image", "python:3.12-slim")

        dockerfile = (
            f"FROM {base_image}\n"
            f"LABEL synaptic.container_id=\"{cid}\" synaptic.model_id=\"{model_id}\"\n"
            f"WORKDIR /app\n"
            f"RUN pip install --no-cache-dir google-genai>=3.12.0 duckdb pyarrow numpy pandas\n"
            f"COPY entrypoint.py container_manifest.json /app/\n"
            f"ENV MODEL_ID=\"{model_id}\" PORT=\"{port}\" MATRIX_MOUNT=\"/matrix\"\n"
            f"EXPOSE {port}\n"
            f"HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:{port}/health')\"\n"
            f"CMD [\"python3\", \"/app/entrypoint.py\"]\n"
        )

        entrypoint_py = (
            f'"""Container gateway entrypoint for {model_id} ({cid})."""\n'
            f"from http.server import BaseHTTPRequestHandler, HTTPServer\n"
            f"import json, os\n\n"
            f"MANIFEST = json.loads(open('/app/container_manifest.json', encoding='utf-8').read())\n\n"
            f"class Handler(BaseHTTPRequestHandler):\n"
            f"    def do_GET(self):\n"
            f"        self.send_response(200)\n"
            f"        self.send_header('Content-Type', 'application/json')\n"
            f"        self.end_headers()\n"
            f"        self.wfile.write(json.dumps({{'status': 'healthy', 'container': MANIFEST}}).encode())\n\n"
            f"if __name__ == '__main__':\n"
            f"    HTTPServer(('0.0.0.0', int(os.environ.get('PORT', {port}))), Handler).serve_forever()\n"
        )

        manifest = {
            **spec,
            "container_id": cid,
            "created_at": now,
            "matrix_binding": "/content/drive/MyDrive/3way matrix",
        }
        manifest_str = json.dumps(manifest, indent=2, ensure_ascii=False)

        df_path, _ = self._mirror_to_forge_stores(
            f"containers/models/{cid}/Dockerfile", dockerfile
        )
        self._mirror_to_forge_stores(f"containers/models/{cid}/entrypoint.py", entrypoint_py)
        mf_path, drive_mf = self._mirror_to_forge_stores(
            f"containers/models/{cid}/container_manifest.json", manifest_str
        )

        if ingest_matrix:
            self._ingest_into_parallel_planes(
                title=spec["display_name"],
                heading=f"MODEL_CONTAINER :: {cid}",
                rel_path=f".agents/containers/models/{cid}/container_manifest.json",
                abs_path=str(mf_path),
                ext=".json",
                platform="gemini+antigravity",
                primary_category="models",
                all_categories=["models", "clusters", "automation"],
                raw_text=manifest_str,
                user_prompt=f"Configure and deploy the containerized model runtime `{cid}` for `{model_id}`.",
                assistant_reply=f"```json\n{manifest_str}\n```\n\n```dockerfile\n{dockerfile}```",
                retrain_epochs=4,
            )

        with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO model_containers
                (container_id, model_id, display_name, provider, modality, context_window,
                 thinking_levels_json, base_image, port, gpu_required, cpu_limit, memory_limit,
                 fallback_model_id, api_mode, dockerfile_path, manifest_path, status, metadata_json,
                 created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cid,
                    model_id,
                    spec["display_name"],
                    spec.get("provider", "google-genai"),
                    spec.get("modality", "text,code"),
                    int(spec.get("context_window", 1000000)),
                    json.dumps(spec.get("thinking_levels", [])),
                    base_image,
                    port,
                    int(spec.get("gpu_required", 0)),
                    str(spec.get("cpu_limit", "2.0")),
                    str(spec.get("memory_limit", "2g")),
                    spec.get("fallback_model_id", ""),
                    spec.get("api_mode", "interactions.create"),
                    str(df_path),
                    drive_mf or str(mf_path),
                    spec.get("status", "ready"),
                    json.dumps(spec.get("metadata", {}), ensure_ascii=False),
                    now,
                    now,
                ),
            )
            conn.commit()
        return {"container_id": cid, "dockerfile": str(df_path), "manifest": str(mf_path)}

    def create_agent_cluster_container(
        self, spec: dict[str, Any], ingest_matrix: bool = True
    ) -> dict[str, Any]:
        """Create a multi-agent cluster container bundle (docker-compose.cluster.yml + manifest) and persist metadata."""
        now = _utc_now()
        clid = _slugify(spec["cluster_id"])
        coord = spec["coordinator_model_container"]
        workers = spec.get("worker_model_containers", [])
        roster = spec.get("agents_roster", [])
        net_bus = spec.get("network_bus", "synaptic_mesh_net")

        services_yaml: list[str] = ["services:"]
        for idx, agent in enumerate(roster, start=1):
            ag_slug = _slugify(agent["name"])
            services_yaml.append(
                f"  {ag_slug}:\n"
                f"    build: ../../models/{coord if idx == 1 else (workers[(idx - 2) % len(workers)] if workers else coord)}\n"
                f"    container_name: {clid}--{ag_slug}\n"
                f"    environment:\n"
                f"      - CLUSTER_ID={clid}\n"
                f"      - AGENT_NAME={ag_slug}\n"
                f"      - AGENT_ROLE={agent.get('role', 'worker')}\n"
                f"      - TARGET_MODEL={agent.get('model', 'gemini-helium')}\n"
                f"    volumes:\n"
                + "".join(f"      - \"{v}\"\n" for v in spec.get("mounted_volumes", []))
                + f"    networks:\n"
                f"      - {net_bus}\n"
            )
        services_yaml.append(f"networks:\n  {net_bus}:\n    driver: bridge\n")
        compose_text = "\n".join(services_yaml)

        manifest = {
            **spec,
            "cluster_id": clid,
            "created_at": now,
            "matrix_persistence": "matrix_metadata.sqlite",
        }
        manifest_str = json.dumps(manifest, indent=2, ensure_ascii=False)

        cmp_path, _ = self._mirror_to_forge_stores(
            f"containers/clusters/{clid}/docker-compose.cluster.yml", compose_text
        )
        mf_path, drive_mf = self._mirror_to_forge_stores(
            f"containers/clusters/{clid}/cluster_manifest.json", manifest_str
        )

        if ingest_matrix:
            self._ingest_into_parallel_planes(
                title=spec["display_name"],
                heading=f"AGENT_CLUSTER_CONTAINER :: {clid}",
                rel_path=f".agents/containers/clusters/{clid}/cluster_manifest.json",
                abs_path=str(mf_path),
                ext=".json",
                platform="gemini+antigravity",
                primary_category="clusters",
                all_categories=["clusters", "agents", "models", "mcp"],
                raw_text=manifest_str,
                user_prompt=f"Orchestrate and containerize the multi-agent cluster `{clid}` ({spec['display_name']}).",
                assistant_reply=f"```yaml\n{compose_text}\n```\n\n```json\n{manifest_str}\n```",
                retrain_epochs=4,
            )

        with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO agent_cluster_containers
                (cluster_id, display_name, topology, coordinator_model_container,
                 worker_containers_json, agents_roster_json, mcp_endpoints_json,
                 mounted_volumes_json, network_bus, replicas, compose_path, manifest_path,
                 status, metadata_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clid,
                    spec["display_name"],
                    spec.get("topology", "hierarchical"),
                    coord,
                    json.dumps(workers),
                    json.dumps(roster),
                    json.dumps(spec.get("mcp_endpoints", [])),
                    json.dumps(spec.get("mounted_volumes", [])),
                    net_bus,
                    int(spec.get("replicas", len(roster))),
                    str(cmp_path),
                    drive_mf or str(mf_path),
                    spec.get("status", "active"),
                    json.dumps(spec.get("metadata", {}), ensure_ascii=False),
                    now,
                    now,
                ),
            )
            conn.commit()
        return {"cluster_id": clid, "compose_path": str(cmp_path), "manifest": str(mf_path)}

    def bootstrap_full_ecosystem(self) -> dict[str, Any]:
        """Enable all 10 abilities, create skill-creator + starter suite, and containerize all models & agent clusters."""
        abilities_df = self.enable_all_abilities()

        # 1. Create the live `skill-creator` skill + CLI helper in .agents/skills/skill-creator/
        skill_creator_body = (
            "Use this skill whenever the user asks to create, scaffold, validate, or persist a new "
            "Antigravity/Gemini **skill**, **knowledge document**, **tool**, **extension/plugin**, "
            "**agent**, **model container**, or **agent cluster container**.\n\n"
            "## Workflow\n"
            "1. Call `SynapticAbilityForge.create_entity(...)` (or run `./scripts/run_helper.py`) with "
            "`entity_type`, `name`, `description`, `body`, and `primary_category`.\n"
            "2. Verify that files landed in `/content/.agents/` and `/content/drive/MyDrive/3way matrix/forge/`.\n"
            "3. For extensions/plugins, validate structure with `agy plugin validate /content/.agents/plugins/<slug>`.\n"
            "4. Confirm the new `chunk_uid` is indexed in `matrix_metadata.sqlite`, `embeddings.npy`, and `append_ledger.jsonl`."
        )
        skill_creator_helper = (
            '"""CLI helper for forging new skills directly into .agents and 3way matrix."""\n'
            "import sys\nfrom pathlib import Path\nsys.path.insert(0, '/content')\n"
            "from synaptic_matrix_brain import PersistentSynapticMatrix, VectorizationEngine\n"
            "from synaptic_ability_forge import SynapticAbilityForge\n\n"
            "if __name__ == '__main__':\n"
            "    name = sys.argv[1] if len(sys.argv) > 1 else 'custom-skill'\n"
            "    desc = sys.argv[2] if len(sys.argv) > 2 else 'Custom forged skill'\n"
            "    mat = PersistentSynapticMatrix()\n"
            "    vec = VectorizationEngine(backend='local_minilm')\n"
            "    forge = SynapticAbilityForge(mat, vec)\n"
            "    print(forge.create_entity('skill', name, desc, '## Steps\\n1. Execute task.', ingest_matrix=True))\n"
        )
        self.create_entity(
            entity_type="skill",
            name="skill-creator",
            description="Creates, validates, vectorizes, and persists new skills, tools, extensions, agents, models, and cluster containers into .agents and the 3way matrix database.",
            body=skill_creator_body,
            primary_category="skills",
            extra_categories=["automation", "tools", "agents"],
            helper_script=skill_creator_helper,
            ingest_matrix=False,
        )

        # 2. Create a live validated Antigravity Extension/Plugin (`synaptic-matrix-extension`)
        self.create_entity(
            entity_type="extension",
            name="synaptic-matrix-extension",
            description="Unified Antigravity extension bundling 3-Way Matrix semantic search, self-healing diagnostics, Docs MCP, and Colab MCP.",
            body="- Always persist forged skills, tools, agents, and cluster manifests into `/content/drive/MyDrive/3way matrix`.\n- Keep embedding spaces isolated by `space_id`.",
            primary_category="mcp",
            extra_categories=["skills", "tools", "clusters"],
            metadata={"homepage": "https://antigravity.google"},
            ingest_matrix=False,
        )

        # 3. Create a live executable Tool (`synaptic_matrix_query`)
        tool_schema = {
            "name": "synaptic_matrix_query",
            "description": "Search the 3-Way Parallel Matrix (Vectors + DuckDB Metadata + Raw Blobs) and optionally record teaching reward feedback.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Semantic search query"},
                    "category_filter": {"type": "string", "description": "Optional domain filter across the 9 categories"},
                    "top_k": {"type": "integer", "description": "Number of results (default 5)"},
                },
                "required": ["query"],
            },
        }
        self.create_entity(
            entity_type="tool",
            name="synaptic-matrix-query",
            description="3-plane semantic retrieval and teaching reinforcement tool across Raw, Vector, and Metadata stores.",
            body=json.dumps(tool_schema, indent=2),
            primary_category="tools",
            extra_categories=["knowledge", "mcp"],
            ingest_matrix=False,
        )

        # 4. Create a live Autonomous Self-Healing Architect Agent (`synaptic-architect-agent`)
        self.create_entity(
            entity_type="agent",
            name="synaptic-architect-agent",
            description="Self-healing coordinator agent that monitors 3way matrix health scores, repairs drifted skills, and dispatches containerized clusters.",
            body="Monitor `healing_queue_df` and `teaching_plan_df`, synthesize missing domain anchors, validate extensions, and warm-start `SynapticSelfHealingNet`.",
            primary_category="agents",
            extra_categories=["clusters", "skills", "models"],
            metadata={
                "model": "gemini-4-neon",
                "fallback_model": "gemini-helium",
                "skills": ["skill-creator", "gemini-api-dev", "gemini-embeddings-rag"],
            },
            ingest_matrix=False,
        )

        # 5. Create all 8 Model Containers & 5 Agent Cluster Containers (batch ingest after loop for speed!)
        for m_spec in DEFAULT_MODEL_CONTAINERS:
            self.create_model_container(m_spec, ingest_matrix=False)

        for c_spec in DEFAULT_CLUSTER_CONTAINERS:
            self.create_agent_cluster_container(c_spec, ingest_matrix=False)

        # Batch-ingest all forged specs & container manifests into the 3-way parallel vector/raw/neural planes in ONE fast pass!
        batch_records: list[dict[str, Any]] = []
        with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:
            ent_rows = conn.execute(
                "SELECT entity_id, entity_type, slug, title, primary_category, categories_json, platform, workspace_path FROM forged_entities"
            ).fetchall()
            mc_rows = conn.execute(
                "SELECT container_id, model_id, display_name, dockerfile_path, manifest_path FROM model_containers"
            ).fetchall()
            cc_rows = conn.execute(
                "SELECT cluster_id, display_name, topology, compose_path, manifest_path FROM agent_cluster_containers"
            ).fetchall()

        for eid, etype, slug, title, pcat, cats_j, plat, wsp in ent_rows:
            p = Path(wsp)
            if not p.exists():
                continue
            txt = scrub_secrets(p.read_text(encoding="utf-8"))
            ch = hashlib.sha256(f"{eid}::{txt}".encode("utf-8")).hexdigest()
            batch_records.append(
                ChunkRecord(
                    chunk_uid=f"chk_{ch[:16]}",
                    asset_id=f"{pcat}_{ch[:12]}",
                    chunk_index=1,
                    title=title,
                    heading=f"FORGED_{etype.upper()} :: {slug}",
                    rel_path=f".agents/{p.relative_to(self.ws_root)}",
                    abs_path=str(p),
                    ext=p.suffix or ".txt",
                    platform=plat,
                    primary_category=pcat,
                    all_categories=json.loads(cats_j),
                    raw_text=txt,
                    user_prompt=f"Load and apply forged {etype} `{slug}` ({title}).",
                    assistant_reply=txt,
                    char_count=len(txt),
                    est_tokens=max(1, len(txt) // 4),
                    code_ratio=0.4,
                    heading_depth=2,
                    has_frontmatter=int(txt.startswith("---")),
                    json_valid=1,
                    has_dead_win_path=0,
                    sha256=ch,
                ).__dict__
            )

        for cid, mid, dname, dfp, _ in mc_rows:
            p = self.ws_root / f"containers/models/{cid}/container_manifest.json"
            if not p.exists():
                continue
            txt = p.read_text(encoding="utf-8")
            ch = hashlib.sha256(f"{cid}::{txt}".encode("utf-8")).hexdigest()
            batch_records.append(
                ChunkRecord(
                    chunk_uid=f"chk_{ch[:16]}",
                    asset_id=f"models_{ch[:12]}",
                    chunk_index=1,
                    title=dname,
                    heading=f"MODEL_CONTAINER :: {cid}",
                    rel_path=f".agents/containers/models/{cid}/container_manifest.json",
                    abs_path=str(p),
                    ext=".json",
                    platform="gemini+antigravity",
                    primary_category="models",
                    all_categories=["models", "clusters", "automation"],
                    raw_text=txt,
                    user_prompt=f"Deploy model container `{cid}` for model `{mid}`.",
                    assistant_reply=f"```json\n{txt}\n```",
                    char_count=len(txt),
                    est_tokens=max(1, len(txt) // 4),
                    code_ratio=0.6,
                    heading_depth=1,
                    has_frontmatter=0,
                    json_valid=1,
                    has_dead_win_path=0,
                    sha256=ch,
                ).__dict__
            )

        for clid, dname, topo, cmpp, _ in cc_rows:
            p = self.ws_root / f"containers/clusters/{clid}/cluster_manifest.json"
            if not p.exists():
                continue
            txt = p.read_text(encoding="utf-8")
            ch = hashlib.sha256(f"{clid}::{txt}".encode("utf-8")).hexdigest()
            batch_records.append(
                ChunkRecord(
                    chunk_uid=f"chk_{ch[:16]}",
                    asset_id=f"clusters_{ch[:12]}",
                    chunk_index=1,
                    title=dname,
                    heading=f"AGENT_CLUSTER_CONTAINER :: {clid} ({topo})",
                    rel_path=f".agents/containers/clusters/{clid}/cluster_manifest.json",
                    abs_path=str(p),
                    ext=".json",
                    platform="gemini+antigravity",
                    primary_category="clusters",
                    all_categories=["clusters", "agents", "models", "mcp"],
                    raw_text=txt,
                    user_prompt=f"Launch containerized agent cluster `{clid}` ({dname}).",
                    assistant_reply=f"```json\n{txt}\n```",
                    char_count=len(txt),
                    est_tokens=max(1, len(txt) // 4),
                    code_ratio=0.6,
                    heading_depth=1,
                    has_frontmatter=0,
                    json_valid=1,
                    has_dead_win_path=0,
                    sha256=ch,
                ).__dict__
            )

        rebuild_report = self.matrix.append_and_rebuild(
            chunks_df=pd.DataFrame(batch_records),
            vectorizer=self.vectorizer,
            epochs=15,
            lr=1.5e-3,
            sync_drive=True,
        )
        self._export_forge_parquets_and_sync()

        return {
            "abilities_enabled": len(abilities_df),
            "forged_entities": len(ent_rows),
            "model_containers": len(mc_rows),
            "agent_cluster_containers": len(cc_rows),
            "total_matrix_chunks": rebuild_report.total_chunks,
            "neural_loss": rebuild_report.final_train_loss,
        }

    def dispatch_cluster_task(self, cluster_id: str, task_prompt: str) -> dict[str, Any]:
        """Interactive cluster dispatcher: routes task across the cluster's containerized agents & models, retrieves 3-plane context, & persists dispatch metadata."""
        now = _utc_now()
        with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:
            row = conn.execute(
                "SELECT display_name, topology, coordinator_model_container, agents_roster_json FROM agent_cluster_containers WHERE cluster_id = ?",
                (cluster_id,),
            ).fetchone()
            if not row:
                raise ValueError(f"Unknown cluster_id: {cluster_id}")
            dname, topo, coord_ctr, roster_j = row
            roster = json.loads(roster_j)

        hits = self.matrix.semantic_parallel_search(
            query=task_prompt, vectorizer=self.vectorizer, top_k=4
        )
        anchors = (
            hits[["chunk_uid", "primary_category", "synaptic_rank", "rel_path"]].to_dict(
                orient="records"
            )
            if not hits.empty
            else []
        )
        routed_agents = [a["name"] for a in roster]
        selected_models = list(dict.fromkeys(a.get("model", "gemini-helium") for a in roster))

        with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:
            conn.execute(
                """
                INSERT INTO cluster_dispatch_log
                (cluster_id, task_prompt, routed_agents_json, selected_models_json, retrieved_anchors_json, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cluster_id,
                    task_prompt,
                    json.dumps(routed_agents),
                    json.dumps(selected_models),
                    json.dumps(anchors),
                    "dispatched_and_persisted",
                    now,
                ),
            )
            conn.commit()

        self._export_forge_parquets_and_sync()
        return {
            "cluster_id": cluster_id,
            "display_name": dname,
            "topology": topo,
            "coordinator_container": coord_ctr,
            "routed_agents": routed_agents,
            "bound_models": selected_models,
            "parallel_context_anchors": anchors,
            "timestamp": now,
        }

    def summary_tables(self) -> dict[str, pd.DataFrame]:
        with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:
            return {
                "abilities": pd.read_sql_query(
                    "SELECT ability_id, display_name, domain, enabled, scope, handler_path FROM abilities_registry ORDER BY ability_id",
                    conn,
                ),
                "forged_entities": pd.read_sql_query(
                    "SELECT entity_id, entity_type, title, primary_category, platform, status, chunk_uid, workspace_path FROM forged_entities ORDER BY created_at DESC",
                    conn,
                ),
                "model_containers": pd.read_sql_query(
                    "SELECT container_id, model_id, provider, port, gpu_required, memory_limit, fallback_model_id, status FROM model_containers ORDER BY port",
                    conn,
                ),
                "cluster_containers": pd.read_sql_query(
                    "SELECT cluster_id, display_name, topology, coordinator_model_container, replicas, network_bus, status FROM agent_cluster_containers ORDER BY cluster_id",
                    conn,
                ),
                "dispatch_log": pd.read_sql_query(
                    "SELECT dispatch_id, cluster_id, task_prompt, routed_agents_json, selected_models_json, status, created_at FROM cluster_dispatch_log ORDER BY dispatch_id DESC LIMIT 20",
                    conn,
                ),
            }


def build_interactive_command_center(forge: SynapticAbilityForge):
    """Build a 5-Tab ipywidgets Interactive Studio in Colab for creating skills/tools/extensions/agents/models & containers."""
    import ipywidgets as widgets
    from IPython.display import clear_output, display

    header_html = widgets.HTML(
        "<div style='padding:10px 14px;border-radius:8px;background:linear-gradient(90deg,#0f172a,#1e3a8a);color:#f8fafc;'>"
        "<b>Synaptic 3-Way Matrix — Interactive Ability Forge & Model/Agent Cluster Studio</b><br/>"
        "<span style='font-size:12px;color:#cbd5e1;'>Every action writes live specs to <code>/content/.agents/</code>, "
        "embeds vectors, updates SQLite + DuckDB Parquet metadata, and persists to Google Drive <code>3way matrix</code>.</span>"
        "</div>"
    )

    # --- TAB 1: ABILITIES SWITCHBOARD ---
    ab_out = widgets.Output()
    ab_df = forge.summary_tables()["abilities"]
    ab_checks: list[widgets.Checkbox] = []
    for row in ab_df.to_dict(orient="records"):
        cb = widgets.Checkbox(
            value=bool(row["enabled"]),
            description=f"{row['display_name']} [{row['domain']}]",
            indent=False,
            layout=widgets.Layout(width="95%"),
        )

        def _on_toggle(change, aid=row["ability_id"]):
            if change["name"] == "value":
                forge.set_ability_state(aid, bool(change["new"]))
                with ab_out:
                    clear_output(wait=True)
                    print(f"Persisted ability `{aid}` -> enabled={change['new']} in matrix_metadata.sqlite & Drive.")

        cb.observe(_on_toggle, names="value")
        ab_checks.append(cb)

    btn_enable_all = widgets.Button(
        description="Enable All Abilities & Sync",
        button_style="success",
        icon="check",
    )

    def _enable_all_clicked(_):
        forge.enable_all_abilities()
        for c in ab_checks:
            c.value = True
        with ab_out:
            clear_output(wait=True)
            display(forge.summary_tables()["abilities"])

    btn_enable_all.on_click(_enable_all_clicked)
    tab_abilities = widgets.VBox([btn_enable_all, widgets.VBox(ab_checks), ab_out])

    # --- TAB 2: UNIVERSAL ENTITY & SKILL CREATOR ---
    e_type = widgets.Dropdown(
        options=[
            ("Skill (SKILL.md + scripts)", "skill"),
            ("Knowledge Card (.md)", "knowledge"),
            ("Executable Tool (JSON Schema + Python)", "tool"),
            ("Antigravity Extension / Plugin (plugin.json + MCP + Rules + Skill)", "extension"),
            ("Autonomous Agent Spec (.json)", "agent"),
            ("Model Routing Profile (.json)", "model"),
        ],
        value="skill",
        description="Create:",
        layout=widgets.Layout(width="70%"),
    )
    e_name = widgets.Text(
        value="autonomous-data-healer",
        description="Name:",
        layout=widgets.Layout(width="70%"),
    )
    e_cat = widgets.Dropdown(
        options=list(ALL_CATEGORIES),
        value="skills",
        description="Category:",
        layout=widgets.Layout(width="45%"),
    )
    e_plat = widgets.Dropdown(
        options=["gemini+antigravity", "antigravity", "gemini"],
        value="gemini+antigravity",
        description="Platform:",
        layout=widgets.Layout(width="45%"),
    )
    e_desc = widgets.Text(
        value="Use this skill when diagnosing, healing, and re-indexing drifted schemas or skills in the 3-way matrix.",
        description="Description:",
        layout=widgets.Layout(width="92%"),
    )
    e_body = widgets.Textarea(
        value="## Steps\n1. Query `matrix.semantic_parallel_search(...)` for target domain.\n2. Validate JSON/frontmatter integrity.\n3. Persist repaired artifact and record positive teaching reward.",
        description="Spec / Body:",
        layout=widgets.Layout(width="92%", height="140px"),
    )
    e_script = widgets.Textarea(
        value="",
        placeholder="Optional Python helper script (saved in scripts/run_helper.py or <tool>_handler.py)",
        description="Helper Code:",
        layout=widgets.Layout(width="92%", height="80px"),
    )
    btn_forge = widgets.Button(
        description="Forge, Vectorize & Persist to Database",
        button_style="primary",
        icon="cogs",
        layout=widgets.Layout(width="340px"),
    )
    forge_out = widgets.Output()

    def _on_forge_clicked(_):
        with forge_out:
            clear_output(wait=True)
            print(f"Forging {e_type.value} `{e_name.value}` and indexing into 3-way parallel storage...")
            res = forge.create_entity(
                entity_type=e_type.value,
                name=e_name.value,
                description=e_desc.value,
                body=e_body.value,
                primary_category=e_cat.value,
                platform=e_plat.value,
                helper_script=e_script.value,
                ingest_matrix=True,
            )
            print("Forged & Persisted:", json.dumps(res, indent=2))
            display(forge.summary_tables()["forged_entities"].head(10))

    btn_forge.on_click(_on_forge_clicked)
    tab_creator = widgets.VBox(
        [
            e_type,
            e_name,
            widgets.HBox([e_cat, e_plat]),
            e_desc,
            e_body,
            e_script,
            btn_forge,
            forge_out,
        ]
    )

    # --- TAB 3: MODEL CONTAINERS FLEET ---
    mc_id = widgets.Text(value="ctr-model-custom-gemma-lora", description="Container ID:", layout=widgets.Layout(width="60%"))
    mc_mid = widgets.Text(value="gemma-3-4b-synaptic-lora", description="Model ID:", layout=widgets.Layout(width="60%"))
    mc_name = widgets.Text(value="Custom Fine-Tuned Gemma 3 Synaptic Container", description="Title:", layout=widgets.Layout(width="80%"))
    mc_port = widgets.IntText(value=9110, description="Port:", layout=widgets.Layout(width="30%"))
    mc_gpu = widgets.Checkbox(value=True, description="GPU Required", indent=False)
    mc_mem = widgets.Text(value="12g", description="Memory:", layout=widgets.Layout(width="30%"))
    btn_mc = widgets.Button(description="Create / Update Model Container", button_style="info", icon="cube", layout=widgets.Layout(width="280px"))
    mc_out = widgets.Output()

    def _refresh_mc():
        with mc_out:
            clear_output(wait=True)
            display(forge.summary_tables()["model_containers"])

    def _on_mc_clicked(_):
        res = forge.create_model_container(
            {
                "container_id": mc_id.value,
                "model_id": mc_mid.value,
                "display_name": mc_name.value,
                "provider": "local-lora-or-genai",
                "modality": "text,code",
                "context_window": 131072,
                "thinking_levels": ["instruct", "high"],
                "base_image": "pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime",
                "port": int(mc_port.value),
                "gpu_required": int(mc_gpu.value),
                "cpu_limit": "4.0",
                "memory_limit": mc_mem.value,
                "fallback_model_id": "gemini-helium",
                "api_mode": "interactions.create",
                "status": "ready",
                "metadata": {"created_via": "interactive_studio"},
            },
            ingest_matrix=True,
        )
        forge._export_forge_parquets_and_sync()
        with mc_out:
            clear_output(wait=True)
            print("Persisted Model Container:", json.dumps(res, indent=2))
            display(forge.summary_tables()["model_containers"])

    btn_mc.on_click(_on_mc_clicked)
    _refresh_mc()
    tab_models = widgets.VBox(
        [mc_id, mc_mid, mc_name, widgets.HBox([mc_port, mc_mem, mc_gpu]), btn_mc, mc_out]
    )

    # --- TAB 4: AGENT CLUSTER CONTAINERS & INTERACTIVE DISPATCH ---
    tables_now = forge.summary_tables()
    cl_select = widgets.Dropdown(
        options=tables_now["cluster_containers"]["cluster_id"].tolist(),
        description="Cluster:",
        layout=widgets.Layout(width="65%"),
    )
    cl_task = widgets.Textarea(
        value="Design a self-healing MCP skill and PowerShell/Python automation bridge using our 3way matrix knowledge.",
        description="Task Brief:",
        layout=widgets.Layout(width="92%", height="80px"),
    )
    btn_dispatch = widgets.Button(
        description="Dispatch Task Across Cluster & Persist Telemetry",
        button_style="warning",
        icon="rocket",
        layout=widgets.Layout(width="360px"),
    )
    cl_new_id = widgets.Text(value="cluster-custom-research-swarm", description="New Cluster:", layout=widgets.Layout(width="55%"))
    cl_new_topo = widgets.Dropdown(
        options=["hierarchical-planner-fanout", "closed-loop-ring", "dual-bus-multiplexed-directors", "staged-pipeline"],
        value="hierarchical-planner-fanout",
        description="Topology:",
        layout=widgets.Layout(width="55%"),
    )
    btn_new_cl = widgets.Button(description="Create New Agent Cluster Container", button_style="info", icon="sitemap", layout=widgets.Layout(width="290px"))
    cl_out = widgets.Output()

    def _show_clusters():
        with cl_out:
            clear_output(wait=True)
            display(forge.summary_tables()["cluster_containers"])

    def _on_dispatch(_):
        res = forge.dispatch_cluster_task(cl_select.value, cl_task.value)
        with cl_out:
            clear_output(wait=True)
            print("Cluster Dispatch Persisted to SQLite & Parquet:")
            print(json.dumps(res, indent=2))
            display(forge.summary_tables()["dispatch_log"].head(5))

    def _on_new_cluster(_):
        cid = cl_new_id.value
        forge.create_agent_cluster_container(
            {
                "cluster_id": cid,
                "display_name": cid.replace("-", " ").title(),
                "topology": cl_new_topo.value,
                "coordinator_model_container": "ctr-model-gemini-4-neon",
                "worker_model_containers": ["ctr-model-gemini-helium", "ctr-model-synaptic-brain-net"],
                "agents_roster": [
                    {"name": "lead-coordinator", "role": "Planning & Synthesis", "model": "gemini-4-neon"},
                    {"name": "domain-specialist", "role": "Execution & Tooling", "model": "gemini-helium"},
                    {"name": "matrix-critic", "role": "Self-Healing & Verification", "model": "synaptic-self-healing-net-v1"},
                ],
                "mcp_endpoints": ["https://gemini-api-docs-mcp.dev", "https://colaboratory.googleapis.com/mcp"],
                "mounted_volumes": ["/content/drive/MyDrive/3way matrix:/matrix:rw"],
                "network_bus": "synaptic_mesh_net",
                "replicas": 3,
                "status": "active",
                "metadata": {"created_via": "interactive_studio"},
            },
            ingest_matrix=True,
        )
        forge._export_forge_parquets_and_sync()
        cl_select.options = forge.summary_tables()["cluster_containers"]["cluster_id"].tolist()
        cl_select.value = _slugify(cid)
        _show_clusters()

    btn_dispatch.on_click(_on_dispatch)
    btn_new_cl.on_click(_on_new_cluster)
    _show_clusters()
    tab_clusters = widgets.VBox(
        [
            cl_select,
            cl_task,
            btn_dispatch,
            widgets.HTML("<hr style='margin:10px 0;'/><b>Create Additional Agent Cluster Container</b>"),
            widgets.HBox([cl_new_id, cl_new_topo]),
            btn_new_cl,
            cl_out,
        ]
    )

    # --- TAB 5: LIVE 3-WAY DATABASE & METADATA EXPLORER ---
    q_box = widgets.Text(
        value="containerized agent cluster and skill creator",
        description="Search:",
        layout=widgets.Layout(width="68%"),
    )
    q_cat = widgets.Dropdown(
        options=[("All 9 Categories", "")] + [(c, c) for c in ALL_CATEGORIES],
        value="",
        description="Filter:",
        layout=widgets.Layout(width="30%"),
    )
    btn_search = widgets.Button(description="Query 3-Way Matrix (Vectors + DuckDB + Raw)", button_style="primary", icon="search", layout=widgets.Layout(width="340px"))
    btn_sync = widgets.Button(description="Sync All Stores to Google Drive", button_style="success", icon="cloud-upload", layout=widgets.Layout(width="260px"))
    db_out = widgets.Output()

    def _on_search(_):
        with db_out:
            clear_output(wait=True)
            res_df = forge.matrix.semantic_parallel_search(
                query=q_box.value,
                vectorizer=forge.vectorizer,
                top_k=6,
                category_filter=q_cat.value or None,
            )
            display(res_df)

    def _on_sync(_):
        synced = forge.matrix.sync_to_drive()
        forge._export_forge_parquets_and_sync()
        with db_out:
            clear_output(wait=True)
            print(f"Synced {len(synced)} core parallel matrix stores + 5 Forge metadata Parquet tables to {forge.matrix.drive_root}")
            display(forge.summary_tables()["forged_entities"])

    btn_search.on_click(_on_search)
    btn_sync.on_click(_on_sync)
    tab_explorer = widgets.VBox(
        [widgets.HBox([q_box, q_cat]), widgets.HBox([btn_search, btn_sync]), db_out]
    )

    tabs = widgets.Tab(
        children=[tab_abilities, tab_creator, tab_models, tab_clusters, tab_explorer]
    )
    for i, title in enumerate(
        [
            "1. Abilities (10)",
            "2. Skill & Entity Forge",
            "3. Model Containers",
            "4. Agent Clusters",
            "5. Matrix DB Explorer",
        ]
    ):
        tabs.set_title(i, title)

    return widgets.VBox([header_html, tabs])
