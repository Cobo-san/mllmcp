#!/usr/bin/env python3
"""Ingests, Re-Injects & Containerizes All Missing Drive Cluster Stacks & Their `.md` / `.txt` / `.dat` Payloads.

Discovers and extracts every uncontainerized cluster stack and paired `.md`, `.txt`, `.dat`, `.md.docx`,
and `.dat.docx` blueprint across Google Drive:
  - `Antigravity_Gemini_Cloud_Vault/living_repository/.dat link/*`
  - `Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san/*`
  - `cobo-san build documents/04_System_Manifests_and_Blueprints/Locutus_master_final.dat`
  - `ServerConfigExport_LOCUTUS_20260618_005816/IPConfig_All.txt` & `Rebuild_ExecutionProfile.ps1`
  - `MyDrive/freebsd_*_plan.md` & `ddh_nvme_preservation_parallel_matrix_blueprint.md`

For each discovered cluster stack:
  1. Creates the container bundle in `.agents/containers/clusters/<cluster_id>/`:
     - `docker-compose.cluster.yml`
     - `cluster_manifest.json`
     - `source_docs/` containing the extracted clean `.md`, `.txt`, and `.dat` companion files!
  2. Containerizes the missing MCP kernel agents (`kernel_memory_mcp` :8101, `kernel_dataflow_mcp` :8102,
     `kernel_validation_mcp` :8103, `kernel_weblauncher_mcp` :8106, `kernel_spark_gemini_mcp` :8107,
     `kernel_antigravity_mcp` :8108, `kernel_exo_cluster_mcp` :8109, `kernel_locutus_709_mcp` :8709).
  3. Vectorizes and persists every extracted `.dat` payload and `.md` cluster blueprint into the 3-Way Matrix
     (`matrix_metadata.sqlite`, `embeddings.npy`, `cross_project_rebuilds.parquet`, `append_ledger.jsonl`).
  4. Regenerates `docker-compose.yml`, `containers-catalog.yaml`, `k8s/synaptic-containers-fleet.yaml`,
     Page 2 HTML portal, and syncs to `synaptic vault bridge` + `Colab Notebooks`.
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sqlite3
import sys
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, "/content")

from synaptic_ability_forge import SynapticAbilityForge
import synaptic_container_fleet_github as scfg
from synaptic_matrix_brain import PersistentSynapticMatrix, VectorizationEngine
import synaptic_vault_sync as svs


DRIVE_MYDRIVE = Path("/content/drive/MyDrive")
DAT_LINK_DIR = DRIVE_MYDRIVE / "Antigravity_Gemini_Cloud_Vault" / "living_repository" / ".dat link"
COBO_DIR = DRIVE_MYDRIVE / "Antigravity_Gemini_Cloud_Vault" / "living_repository" / "cobo-san"
COBO_BUILD_DOCS = DRIVE_MYDRIVE / "cobo-san build documents" / "04_System_Manifests_and_Blueprints"
LOCUTUS_EXPORT_DIR = DRIVE_MYDRIVE / "ServerConfigExport_LOCUTUS_20260618_005816"


def extract_text_from_drive_file(path: Path) -> str:
    """Extracts clean text from plain .md/.txt/.dat/.json/.ps1 OR Word-wrapped .md.docx / .dat.docx files."""
    if not path.exists():
        return ""
    if path.suffix.lower() == ".docx":
        try:
            with zipfile.ZipFile(path) as zf:
                xml_bytes = zf.read("word/document.xml")
            root = ET.fromstring(xml_bytes)
            paragraphs: list[str] = []
            for p_el in root.iter():
                if p_el.tag.endswith("}p"):
                    runs = [t.text for t in p_el.iter() if t.tag.endswith("}t") and t.text]
                    if runs:
                        paragraphs.append("".join(runs))
            text = "\n".join(paragraphs).strip()
            return svs.scrub_secrets(text)
        except Exception as exc:
            return f"# Error reading docx {path.name}: {exc}\n"
    raw = path.read_text(encoding="utf-8", errors="replace")
    return svs.scrub_secrets(raw)


MISSING_DAT_MD_TXT_CLUSTER_STACKS: list[dict] = [
    {
        "cluster_id": "cluster-rebuilt-neuro-dataflow-3node-loops",
        "source_project": "Locutus Matrix (.dat link Neuro-Dataflow)",
        "source_artifact": "CLUSTER_NEURO_DATAFLOW_ARCHITECTURE.md.docx + PRIME_AGENT_KNOWLEDGE_PAYLOAD.dat.docx",
        "display_name": "Locutus Neuro-Dataflow 3-Node Cluster Hierarchy (2 Loop Agents/Node + Memory/Dataflow/Validation MCPs)",
        "topology": "conductor-3node-dual-loop-neuro-dataflow",
        "coordinator_model_container": "ctr-local-qenta-llama33-70b",
        "worker_model_containers": [
            "ctr-local-qenta-qwen25-coder-32b",
            "ctr-local-qenta-deepseek-r1-70b",
            "ctr-local-uao-codestral-22b",
        ],
        "agents_roster": [
            {"name": "uao-supreme-conductor-8100", "role": "Port 8100 Supreme Conductor (0x41494756 IPC)", "model": "Llama-3.3-70B-Instruct"},
            {"name": "compute-cluster-mgr-01", "role": "Cluster 1 Primary Compute Manager + Loop 01A/01B (Drive C: :ro)", "model": "Qwen-2.5-Coder-32B"},
            {"name": "storage-cluster-mgr-02", "role": "Cluster 2 Storage & NVMe Manager + Loop 02A/02B (Drive D:/E: :ro)", "model": "DeepSeek-R1-70B"},
            {"name": "cloud-edge-mgr-03", "role": "Cluster 3 Multi-Cloud Edge Mirror Manager + Loop 03A/03B", "model": "Codestral-22B-v0.1-Q5_K_M"},
            {"name": "kernel-memory-dataflow-validation", "role": "Ports 8101-8103 Memory, Binary IPC Dataflow & Zero-Error Validation MCPs", "model": "synaptic-self-healing-net-v1"},
        ],
        "mcp_endpoints": [
            "http://localhost:8100/conductor",
            "http://localhost:8101/kernel_memory_mcp",
            "http://localhost:8102/kernel_dataflow_mcp",
            "http://localhost:8103/kernel_validation_mcp",
        ],
        "mounted_volumes": ["./matrix_data:/matrix:ro", "/dev/shm:/ram_stream:rw"],
        "network_bus": "locutus_neuro_dataflow_0x41494756_bus",
        "replicas": 9,
        "companion_sources": [
            ("CLUSTER_NEURO_DATAFLOW_ARCHITECTURE.md", DAT_LINK_DIR / "CLUSTER_NEURO_DATAFLOW_ARCHITECTURE.md.docx"),
            ("PRIME_AGENT_KNOWLEDGE_PAYLOAD.dat", DAT_LINK_DIR / "PRIME_AGENT_KNOWLEDGE_PAYLOAD.dat.docx"),
            ("SOFTWARE_KNOWLEDGE_OPTIMIZATION.dat", DAT_LINK_DIR / "SOFTWARE_KNOWLEDGE_OPTIMIZATION.dat.docx"),
            ("TargetDirectories.txt", DAT_LINK_DIR / "TargetDirectories.txt"),
        ],
    },
    {
        "cluster_id": "cluster-rebuilt-weblauncher-spark-exo-p2p",
        "source_project": "Gemini Spark / WebLauncher & Exo P2P Mesh (.dat link)",
        "source_artifact": "ANTIGRAVITY_WEBLAUNCHER_SPARK_EXO_BLUEPRINT.md.docx + ANTIGRAVITY_WEBLAUNCHER_SPARK_EXO.dat.docx",
        "display_name": "Antigravity WebLauncher, Spark Gemini, Anaconda Studio & Exo P2P Cluster Stack (Ports 8106-8109 & GUI 52415)",
        "topology": "weblauncher-spark-exo-p2p-mesh",
        "coordinator_model_container": "ctr-local-qenta-llama33-70b",
        "worker_model_containers": [
            "ctr-local-qenta-qwen25-coder-32b",
            "ctr-local-uao-codestral-22b",
            "ctr-local-microllm-qwen25-05b-llama-cpp",
        ],
        "agents_roster": [
            {"name": "kernel-weblauncher-mcp-8106", "role": "Port 8106 Browser/GUI Automation & Dashboard Launcher MCP", "model": "gemini-4-neon"},
            {"name": "kernel-spark-gemini-mcp-8107", "role": "Port 8107 Apache Spark Distributed DataFrame & Gemini Spark MCP", "model": "Llama-3.3-70B-Instruct"},
            {"name": "kernel-antigravity-mcp-8108", "role": "Port 8108 Anaconda AI Studio & VS Code Full-Weight Antigravity MCP", "model": "Qwen-2.5-Coder-32B"},
            {"name": "kernel-exo-cluster-mcp-8109", "role": "Port 8109 + GUI 52415 Exo Local P2P llama.cpp Cluster Mesh & CEGR Genomics", "model": "Codestral-22B-v0.1-Q5_K_M"},
        ],
        "mcp_endpoints": [
            "http://localhost:8106/weblauncher",
            "http://localhost:8107/spark_gemini",
            "http://localhost:8108/antigravity",
            "http://localhost:8109/exo_cluster",
            "http://localhost:52415",
        ],
        "mounted_volumes": ["./matrix_data:/matrix:ro", "/dev/shm:/ram_stream:rw"],
        "network_bus": "spark_weblauncher_exo_p2p_bus",
        "replicas": 4,
        "companion_sources": [
            ("ANTIGRAVITY_WEBLAUNCHER_SPARK_EXO_BLUEPRINT.md", DAT_LINK_DIR / "ANTIGRAVITY_WEBLAUNCHER_SPARK_EXO_BLUEPRINT.md.docx"),
            ("ANTIGRAVITY_WEBLAUNCHER_SPARK_EXO.dat", DAT_LINK_DIR / "ANTIGRAVITY_WEBLAUNCHER_SPARK_EXO.dat.docx"),
            ("EXO_OPTIMIZATION_AND_SCRIPTMANAGER_GENOMICS_BLUEPRINT.md", DAT_LINK_DIR / "EXO_OPTIMIZATION_AND_SCRIPTMANAGER_GENOMICS_BLUEPRINT.md.docx"),
            ("EXO_OPTIMIZATION_PAYLOAD.dat", DAT_LINK_DIR / "EXO_OPTIMIZATION_PAYLOAD.dat.docx"),
            ("EXO_USER_ENDPOINT_GUI_SETUP_BLUEPRINT.md", DAT_LINK_DIR / "EXO_USER_ENDPOINT_GUI_SETUP_BLUEPRINT.md.docx"),
            ("EXO_USER_ENDPOINT_GUI_SETUP.dat", DAT_LINK_DIR / "EXO_USER_ENDPOINT_GUI_SETUP.dat.docx"),
            ("Spark_Multi_Assembly_Orchestration_Blueprint.md", DAT_LINK_DIR / "Spark_Multi_Assembly_Orchestration_Blueprint.md.docx"),
        ],
    },
    {
        "cluster_id": "cluster-rebuilt-locutus-prime-709-tridrive",
        "source_project": "Locutus Prime & Locutus_709 Tri-Drive Gateway",
        "source_artifact": "Locutus_master_final.dat + locutus-prime.dat.docx + LOCUTUS_709_TRI_DRIVE_REPLICATION_REPORT.md.docx",
        "display_name": "Locutus Prime Neural Gateway (19-20 MCP Kernels / 105 Routes) & Locutus_709 Tri-Drive Read-Only Clone Cluster",
        "topology": "tri-drive-readonly-neural-gateway",
        "coordinator_model_container": "ctr-local-qenta-llama33-70b",
        "worker_model_containers": [
            "ctr-local-qenta-deepseek-r1-70b",
            "ctr-local-qenta-qwen25-coder-32b",
            "ctr-local-intel-onemkl-hyper-router",
        ],
        "agents_roster": [
            {"name": "locutus-prime-supervisor-8090", "role": "Port 8090 Locutus Supreme Core (19 MCP Kernels, 105 Synaptic Routes)", "model": "Llama-3.3-70B-Instruct"},
            {"name": "locutus-709-tridrive-clone-8709", "role": "Port 8709 Agent_709 Tri-Drive C:/D:/E: chmod 444 Read-Only Clone", "model": "Qwen-2.5-Coder-32B"},
            {"name": "locutus-reinjector-telemetry", "role": "7-Payload .dat Stream Re-Injector & Sub-Microsecond IPC Echo Verifier", "model": "DeepSeek-R1-70B"},
            {"name": "locutus-server-recovery-profile", "role": "ServerConfigExport_LOCUTUS DSCv3 & IPConfig Network Recovery Node", "model": "intel-onemkl-hyper-kernel-router"},
        ],
        "mcp_endpoints": [
            "http://localhost:8090/locutus_prime",
            "http://localhost:8709/kernel_locutus_709_mcp",
            "http://localhost:8100/conductor",
        ],
        "mounted_volumes": ["./matrix_data:/matrix:ro", "/dev/shm:/ram_stream:rw"],
        "network_bus": "locutus_prime_709_tridrive_bus",
        "replicas": 4,
        "companion_sources": [
            ("Locutus_master_final.dat", COBO_BUILD_DOCS / "Locutus_master_final.dat"),
            ("locutus-prime.dat", DAT_LINK_DIR / "locutus-prime.dat.docx"),
            ("locutus-prime.md", DAT_LINK_DIR / "locutus-prime.md.docx"),
            ("LOCUTUS_NEURAL_GATEWAY_AGENTIC_REBUILD.md", DAT_LINK_DIR / "LOCUTUS_NEURAL_GATEWAY_AGENTIC_REBUILD.md.docx"),
            ("LOCUTUS_709_TRI_DRIVE_REPLICATION_REPORT.md", DAT_LINK_DIR / "LOCUTUS_709_TRI_DRIVE_REPLICATION_REPORT.md.docx"),
            ("REINJECT_ALL_DAT_PAYLOADS_LIVE_EXECUTION_REPORT.md", DAT_LINK_DIR / "REINJECT_ALL_DAT_PAYLOADS_LIVE_EXECUTION_REPORT.md.docx"),
            ("IPConfig_All.txt", LOCUTUS_EXPORT_DIR / "IPConfig_All.txt"),
        ],
    },
    {
        "cluster_id": "cluster-rebuilt-freebsd15-8tier-ddh-ramstream",
        "source_project": "FreeBSD 15 Hyper-V 8-Tier Matrix & DDH Read-Only NVMe",
        "source_artifact": "FREEBSD_15_HYPERV_RAM_DATASTREAM_ARCHITECTURE.md.docx + FREEBSD_15_PARALLEL_MATRIX_8TIER.dat.docx + ddr5_ram_kvm_readonly_nvme_blueprint.md",
        "display_name": "FreeBSD 15 Bare-Metal Hyper-V 8-Tier Parallel Matrix & DDR5 RAM-Stream / Read-Only NVMe (:ro / chmod 444) Cluster",
        "topology": "8tier-ddr5-ramstream-ddh-readonly-stack",
        "coordinator_model_container": "ctr-local-sovereign-kernel-llm",
        "worker_model_containers": [
            "ctr-local-intel-onemkl-hyper-router",
            "ctr-local-living-avx2-simd",
            "ctr-model-synaptic-brain-net",
        ],
        "agents_roster": [
            {"name": "freebsd15-xfce-hyperv-node", "role": "Layer 5 FreeBSD 15 Hyper-V / Oracle Cloud Desktop & Cross-OS Bridge", "model": "sovereign-airgapped-gemma3-4b-it"},
            {"name": "ddr5-tmpfs-ramstream-replicator", "role": "Layer 2 1024MB /dev/shm Ring-Buffer Live Model & Vector Streamer", "model": "intel-onemkl-hyper-kernel-router"},
            {"name": "ddh-nvme-chmod444-guardian", "role": "Layer 3 Direct Disk Handling (DDH) Read-Only (:ro / 0444) Weight Lock", "model": "avx2-native-simd-cpu-engine"},
            {"name": "parallel-8tier-sqlite-wal-db", "role": "Layer 8 Parallel Matrix JSONL + SQLite WAL + DuckDB Parquet Synchronizer", "model": "synaptic-self-healing-net-v1"},
        ],
        "mcp_endpoints": ["http://localhost:8088/freebsd15_bridge", "http://localhost:8089/ddr5_ramstream"],
        "mounted_volumes": ["./matrix_data:/matrix:ro", "/dev/shm:/ddr5_ringbuffer:rw"],
        "network_bus": "freebsd15_8tier_ddh_ram_bus",
        "replicas": 4,
        "companion_sources": [
            ("FREEBSD_15_HYPERV_RAM_DATASTREAM_ARCHITECTURE.md", DAT_LINK_DIR / "FREEBSD_15_HYPERV_RAM_DATASTREAM_ARCHITECTURE.md.docx"),
            ("FREEBSD_15_PARALLEL_MATRIX_8TIER.dat", DAT_LINK_DIR / "FREEBSD_15_PARALLEL_MATRIX_8TIER.dat.docx"),
            ("ddr5_ram_kvm_readonly_nvme_blueprint.md", COBO_DIR / "ddr5_ram_kvm_readonly_nvme_blueprint.md"),
            ("ddh_nvme_preservation_parallel_matrix_blueprint.md", DRIVE_MYDRIVE / "ddh_nvme_preservation_parallel_matrix_blueprint.md"),
            ("freebsd_cross_os_bridge_plan.md", DRIVE_MYDRIVE / "freebsd_cross_os_bridge_plan.md"),
            ("freebsd_oracle_cloud_desktop_blueprint.md", DRIVE_MYDRIVE / "freebsd_oracle_cloud_desktop_blueprint.md"),
        ],
    },
    {
        "cluster_id": "cluster-rebuilt-anaconda-fastbuild-intel-aipc",
        "source_project": "Anaconda Master AI Platform & Intel AI PC OpenVINO KVM (.dat link + cobo-san)",
        "source_artifact": "anaconda_master_ai_platform_stack.md + AGENTIC_FAST_BUILD_ORCHESTRATOR.md.docx + AGENTIC_KNOWLEDGE_INJECTOR.dat.docx + INTEL_AIPC_KVM_LEARNED_INJECTOR.dat.docx",
        "display_name": "Anaconda Master AI Platform (16D Vector RAG + On-Prem PSM) & Intel AI PC OpenVINO 2026.2 Fast-Build Cluster",
        "topology": "4tier-anaconda-openvino-fastbuild-mesh",
        "coordinator_model_container": "ctr-local-intel-onemkl-hyper-router",
        "worker_model_containers": [
            "ctr-local-qenta-llama33-70b",
            "ctr-local-qenta-qwen25-coder-32b",
            "ctr-model-hybrid-embeddings",
        ],
        "agents_roster": [
            {"name": "anaconda-agent-studio-psm-hub", "role": "Anaconda Main Hub, On-Prem PSM, Workbench & 16D Synaptic Vector RAG", "model": "Llama-3.3-70B-Instruct"},
            {"name": "uao-fastbuild-4tier-orchestrator", "role": "UAO-AGENTIC-FASTBUILD-01 (Win11 + AlmaLinux-10 + Ubuntu 24.04 + Oracle)", "model": "Qwen-2.5-Coder-32B"},
            {"name": "intel-aipc-openvino-kvm-engine", "role": "OpenVINO 2026.2 CPU/NPU/GPU + oneAPI oneMKL/oneDNN + pKVM RAM Engine", "model": "intel-onemkl-hyper-kernel-router"},
            {"name": "vscode-insiders-antigravity-clone", "role": "VS Code Insiders Full-Size On-Prem Antigravity Clone & 4 MCP Bridges", "model": "gemini-embedding-2"},
        ],
        "mcp_endpoints": ["http://localhost:8089/openvino_onemkl", "http://localhost:8108/anaconda_studio"],
        "mounted_volumes": ["./matrix_data:/matrix:ro", "/dev/shm:/kvm_ram:rw"],
        "network_bus": "anaconda_intel_aipc_fastbuild_bus",
        "replicas": 4,
        "companion_sources": [
            ("anaconda_master_ai_platform_stack.md", COBO_DIR / "anaconda_master_ai_platform_stack.md"),
            ("AGENTIC_FAST_BUILD_ORCHESTRATOR.md", DAT_LINK_DIR / "AGENTIC_FAST_BUILD_ORCHESTRATOR.md.docx"),
            ("AGENTIC_KNOWLEDGE_INJECTOR.dat", DAT_LINK_DIR / "AGENTIC_KNOWLEDGE_INJECTOR.dat.docx"),
            ("INTEL_AIPC_KVM_LEARNED_INJECTOR.dat", DAT_LINK_DIR / "INTEL_AIPC_KVM_LEARNED_INJECTOR.dat.docx"),
            ("VSCODE_INSIDERS_AGENTIC_ANTIGRAVITY_CLONE_BLUEPRINT.md", DAT_LINK_DIR / "VSCODE_INSIDERS_AGENTIC_ANTIGRAVITY_CLONE_BLUEPRINT.md.docx"),
            ("requirements.txt", COBO_DIR / "requirements.txt"),
        ],
    },
    {
        "cluster_id": "cluster-rebuilt-multimodal-av-voice-tunnel-bridge",
        "source_project": "Multi-Modal AV Production Pipeline & Synaptic Vault Bridge / Tunnel Agent",
        "source_artifact": "complete_multimodal_audio_video_visual_workflows_blueprint.md + tunnel-agent/index.js + vault_mcp_server.py",
        "display_name": "Multi-Modal Voice/Vision/Video Production Pipeline (Ports 8094-8099) & Synaptic Vault HTTPS/Tunnel MCP Bridge Cluster",
        "topology": "multimodal-av-and-vault-tunnel-bridge",
        "coordinator_model_container": "ctr-model-gemini-live-omni",
        "worker_model_containers": [
            "ctr-local-qenta-whisper-piper",
            "ctr-local-qenta-llava-qwen2vl",
            "ctr-local-qenta-flux-musicgen",
        ],
        "agents_roster": [
            {"name": "voice-stt-tts-channel-8094", "role": "Port 8094/8095 Whisper.cpp (<45ms STT) + Piper Neural TTS Live Voice Loop", "model": "whisper-cpp+piper-tts"},
            {"name": "vision-ocr-diagram-channel-8096", "role": "Port 8096 LLaVA-1.6 / Qwen2-VL Terminal OCR & UI Diagram Parser", "model": "llava-v1.6-qwen2-vl"},
            {"name": "media-flux-svd-musicgen-8097", "role": "Ports 8097-8099 FLUX.1-schnell, Meta MusicGen & SVD-XT Video Generator", "model": "flux1-schnell-musicgen"},
            {"name": "synaptic-vault-tunnel-mcp-bridge", "role": "Synaptic Vault MCP Server + Node Tunnel-Agent & Dual-Space Vector Bridge", "model": "gemini-4-neon"},
        ],
        "mcp_endpoints": [
            "http://localhost:8094/voice_mcp",
            "http://localhost:8096/vision_mcp",
            "http://localhost:8097/media_mcp",
            "http://localhost:8112/vault_bridge_mcp",
        ],
        "mounted_volumes": ["./matrix_data:/matrix:ro"],
        "network_bus": "multimodal_av_vault_tunnel_bus",
        "replicas": 4,
        "companion_sources": [
            ("complete_multimodal_audio_video_visual_workflows_blueprint.md", COBO_DIR / "complete_multimodal_audio_video_visual_workflows_blueprint.md"),
            ("tunnel_agent_README.md", DRIVE_MYDRIVE / "tunnel-agent" / "README.md"),
            ("SYNAPTIC_PARALLEL_RULES_v1.yaml", DRIVE_MYDRIVE / "synaptic vault bridge" / "SYNAPTIC_PARALLEL_RULES_v1.yaml"),
            ("link.txt", DAT_LINK_DIR / "link.txt"),
        ],
    },
]


MISSING_DAT_KERNEL_AGENTS: list[dict] = [
    {
        "slug": "kernel-memory-dataflow-validation-mcp-agent",
        "container_id": "ctr-agent-kernel-memory-dataflow-validation-mcp",
        "display_name": "Locutus Neuro-Dataflow Memory, Binary IPC & Zero-Error Validation MCP Agent (Ports 8101-8103)",
        "role": "16D Vector RAG Memory (:8101), 0x41494756 Binary IPC (:8102) & Null-Error Self-Healing Loop (:8103)",
        "source_project": "Locutus Matrix (.dat link Neuro-Dataflow)",
        "source_artifact": "CLUSTER_NEURO_DATAFLOW_ARCHITECTURE.md.docx",
        "bound_model": "synaptic-self-healing-net-v1",
        "fallback_model": "gemini-helium",
        "port": 8103,
    },
    {
        "slug": "kernel-weblauncher-spark-antigravity-mcp-agent",
        "container_id": "ctr-agent-kernel-weblauncher-spark-mcp",
        "display_name": "WebLauncher, Apache Spark Gemini & Anaconda Antigravity Studio MCP Agent (Ports 8106-8108)",
        "role": "Browser/GUI Launcher (:8106), Spark Distributed DataFrame (:8107) & Full-Weight Studio (:8108)",
        "source_project": "Gemini Spark / WebLauncher (.dat link)",
        "source_artifact": "ANTIGRAVITY_WEBLAUNCHER_SPARK_EXO.dat.docx",
        "bound_model": "Llama-3.3-70B-Instruct",
        "fallback_model": "gemini-4-neon",
        "port": 8106,
    },
    {
        "slug": "kernel-exo-p2p-genomics-mcp-agent",
        "container_id": "ctr-agent-kernel-exo-p2p-genomics-mcp",
        "display_name": "Exo Local P2P llama.cpp Cluster Mesh & CEGR ScriptManager Genomics MCP Agent (Port 8109 / GUI 52415)",
        "role": "Exo P2P Inference Mesh (:8109 / :52415) & 8 CEGR CDT Heatmap/Composite Genomics Tools",
        "source_project": "Exo P2P Cluster (.dat link)",
        "source_artifact": "EXO_OPTIMIZATION_PAYLOAD.dat.docx",
        "bound_model": "Codestral-22B-v0.1-Q5_K_M",
        "fallback_model": "gemini-helium",
        "port": 8109,
    },
    {
        "slug": "kernel-locutus-709-tridrive-clone-agent",
        "container_id": "ctr-agent-locutus-709-tridrive-clone",
        "display_name": "Locutus_709 (Agent_709) Tri-Drive Read-Only Replicated Clone MCP Agent (Port 8709)",
        "role": "Tri-Drive (C:/D:/E:) chmod 444 Read-Only Agentic Clone & DDR5 RAM Streamer",
        "source_project": "Locutus_709 Tri-Drive Replication (.dat link)",
        "source_artifact": "LOCUTUS_709_TRI_DRIVE_REPLICATION_REPORT.md.docx",
        "bound_model": "Qwen-2.5-Coder-32B",
        "fallback_model": "gemini-4-neon",
        "port": 8709,
    },
]


def backfill_existing_cluster_companion_docs(forge: SynapticAbilityForge) -> list[str]:
    """Attaches corresponding Drive .md / .txt / .dat source docs directly into already-created cluster directories too."""
    existing_map = {
        "cluster-rebuilt-cobo-mirror-assembly-ring": [
            ("cluster_agent_org_chart.md", COBO_DIR / "cluster_agent_org_chart.md"),
            ("cobo-san_manifest.json", COBO_DIR / "cobo-san_manifest.json"),
        ],
        "cluster-rebuilt-cobo-7microservice-golden-stack": [
            ("cobo_docker_containerization_plan.md", COBO_DIR / "cobo_docker_containerization_plan.md"),
            ("master_saved_memory_vault.md", COBO_DIR / "master_saved_memory_vault.md"),
            ("master_system_export_report.md", COBO_DIR / "master_system_export_report.md"),
        ],
        "cluster-rebuilt-qenta-v17-quantum-mesh": [
            ("QENTA_PRIME_AGENT_COMPLETE.md", DRIVE_MYDRIVE / "QENTA-PRIME Project Sources" / "QENTA_PRIME_AGENT_COMPLETE.md"),
            ("mcp_synaptic_kernel_config.json", DRIVE_MYDRIVE / "QENTA-PRIME Project Sources" / "mcp_synaptic_kernel_config.json"),
        ],
        "cluster-rebuilt-hyperv-architect": [
            ("HyperV_Architect_README.md", DRIVE_MYDRIVE / "HyperV_Architect" / "README.md"),
        ],
        "cluster-rebuilt-sovereign-alma-freebsd": [
            ("AlmaLinux_Enterprise_BareMetal_Build_Plan.md", DAT_LINK_DIR / "AlmaLinux_Enterprise_BareMetal_Build_Plan.md.docx"),
            ("freebsd_vm_sandbox_master_plan.md", DRIVE_MYDRIVE / "freebsd_vm_sandbox_master_plan.md"),
        ],
        "cluster-dual-motorola-crostini-nested-microllm": [
            ("01234-microllm-nested-mcp-pin.md", Path("/content/.agents/knowledge/01234-microllm-nested-mcp-pin.md")),
            ("01234-microllm-nested-mcp-servers-pin.md", Path("/content/memory/01234-microllm-nested-mcp-servers-pin.md")),
        ],
    }
    attached = []
    for clid, pairs in existing_map.items():
        for out_name, src_path in pairs:
            if src_path.exists():
                txt = extract_text_from_drive_file(src_path)
                if txt:
                    rel = f"containers/clusters/{clid}/source_docs/{out_name}"
                    forge._mirror_to_forge_stores(rel, txt)
                    attached.append(rel)
    return attached


def ingest_and_containerize_all_missing_drive_clusters() -> dict:
    drive_root = DRIVE_MYDRIVE / "3way matrix"
    matrix = PersistentSynapticMatrix(
        local_root=Path("/content/3way_matrix_local"),
        drive_matrix_root=drive_root,
    )
    vectorizer = VectorizationEngine(backend="local_minilm")
    forge = SynapticAbilityForge(matrix=matrix, vectorizer=vectorizer)
    scfg._ensure_agent_containers_table(matrix.sqlite_path)

    now = scfg.utc_now()
    created_clusters: list[str] = []
    extracted_companion_files: list[str] = []

    # 1. Containerize all 6 missing .dat / .md / .txt Drive cluster stacks + bundle their extracted companion docs
    for spec in MISSING_DAT_MD_TXT_CLUSTER_STACKS:
        clid = spec["cluster_id"]
        companion_sources = spec.get("companion_sources", [])
        clean_spec = {k: v for k, v in spec.items() if k != "companion_sources"}

        companion_names = [name for name, _ in companion_sources]
        res = forge.create_agent_cluster_container(
            {
                **clean_spec,
                "status": "rebuilt_active",
                "metadata": {
                    "source_project": spec["source_project"],
                    "source_artifact": spec["source_artifact"],
                    "companion_docs": companion_names,
                    "ipc_magic": "0x41494756",
                    "nvme_policy": "READ_ONLY_CHMOD_444",
                },
            },
            ingest_matrix=True,
        )
        created_clusters.append(clid)

        combined_corpus_parts = [f"# Cluster Companion Corpus :: {spec['display_name']}\n"]
        for out_name, src_path in companion_sources:
            extracted = extract_text_from_drive_file(src_path)
            if not extracted:
                continue
            rel_doc = f"containers/clusters/{clid}/source_docs/{out_name}"
            forge._mirror_to_forge_stores(rel_doc, extracted)
            extracted_companion_files.append(rel_doc)
            combined_corpus_parts.append(f"\n## Source File: `{out_name}` (from `{src_path.name}`)\n\n{extracted[:6000]}\n")

        # Also index the extracted .dat + .md + .txt corpus as a searchable knowledge card in the 3-Way Matrix
        forge.create_entity(
            entity_type="knowledge",
            name=f"{clid}-dat-md-txt-corpus",
            description=f"Extracted Drive .md, .txt, and .dat knowledge payloads for `{clid}` ({spec['display_name']}).",
            body="\n".join(combined_corpus_parts),
            primary_category="clusters",
            extra_categories=["knowledge", "mcp", "models", "automation"],
            metadata={"cluster_id": clid, "companion_files": companion_names},
            ingest_matrix=True,
        )

        with sqlite3.connect(matrix.sqlite_path, timeout=30.0) as conn:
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
                    spec["source_project"],
                    spec["source_artifact"],
                    spec["network_bus"],
                    spec["topology"],
                    int(spec["replicas"]),
                    0,
                    str(Path(res["compose_path"]).parent),
                    "rebuilt_with_dat_md_txt_docs",
                    json.dumps({**clean_spec, "companion_docs": companion_names}, ensure_ascii=False),
                    now,
                ),
            )
            conn.commit()

    # 2. Backfill companion .md/.txt/.dat docs into existing cluster folders as well
    backfilled_docs = backfill_existing_cluster_companion_docs(forge)

    # 3. Containerize the 4 missing .dat MCP kernel standalone agents (Ports 8101-8103, 8106-8108, 8109, 8709)
    created_agents: list[str] = []
    for ag in MISSING_DAT_KERNEL_AGENTS:
        slug = ag["slug"]
        cid = ag["container_id"]
        port = int(ag["port"])

        forge.create_entity(
            entity_type="agent",
            name=slug,
            description=f"{ag['display_name']} — {ag['role']}",
            body=f"Containerized MCP Kernel Agent `{cid}` on port `{port}` rebuilt from `{ag['source_artifact']}`.",
            primary_category="agents",
            extra_categories=["clusters", "mcp", "automation"],
            metadata={
                "model": ag["bound_model"],
                "fallback_model": ag["fallback_model"],
                "skills": ["nested-microllm-edge-mcp", "skill-creator"],
            },
            ingest_matrix=True,
        )

        dockerfile = (
            "FROM python:3.12-slim\n"
            f'LABEL synaptic.container_id="{cid}" synaptic.agent_slug="{slug}"\n'
            "WORKDIR /app\n"
            "COPY entrypoint.py container_manifest.json agent_container.yaml /app/\n"
            f'ENV PORT="{port}" AGENT_SLUG="{slug}" IPC_MAGIC="0x41494756"\n'
            f"EXPOSE {port}\n"
            'CMD ["python3", "/app/entrypoint.py"]\n'
        )
        entrypoint_py = (
            f'"""MCP Kernel Gateway for {cid} ({slug}) on port {port}."""\n'
            "from http.server import BaseHTTPRequestHandler, HTTPServer\n"
            "import json, os\n\n"
            "MANIFEST = json.loads(open('/app/container_manifest.json', encoding='utf-8').read())\n\n"
            "class Handler(BaseHTTPRequestHandler):\n"
            "    def do_GET(self):\n"
            "        self.send_response(200)\n"
            "        self.send_header('Content-Type', 'application/json')\n"
            "        self.end_headers()\n"
            "        self.wfile.write(json.dumps({'status': 'ONLINE_ACTIVE', 'ipc_magic': '0x41494756', 'agent': MANIFEST}).encode())\n\n"
            "if __name__ == '__main__':\n"
            f"    HTTPServer(('0.0.0.0', int(os.environ.get('PORT', {port}))), Handler).serve_forever()\n"
        )
        agent_yaml = (
            f"container_id: {cid}\n"
            f"agent_slug: {slug}\n"
            f"display_name: {json.dumps(ag['display_name'])}\n"
            f"role: {json.dumps(ag['role'])}\n"
            f"port: {port}\n"
            "ipc_header_magic: '0x41494756'\n"
            f"bound_model: {ag['bound_model']}\n"
            f"fallback_model: {ag['fallback_model']}\n"
        )
        manifest_str = json.dumps({**ag, "ipc_magic": "0x41494756", "nvme_policy": "READ_ONLY_CHMOD_444"}, indent=2)

        df_path, _ = forge._mirror_to_forge_stores(f"containers/agents/{cid}/Dockerfile", dockerfile)
        forge._mirror_to_forge_stores(f"containers/agents/{cid}/Dockerfile.codespaces", dockerfile)
        forge._mirror_to_forge_stores(f"containers/agents/{cid}/entrypoint.py", entrypoint_py)
        ym_path, _ = forge._mirror_to_forge_stores(f"containers/agents/{cid}/agent_container.yaml", agent_yaml)
        mf_path, _ = forge._mirror_to_forge_stores(f"containers/agents/{cid}/container_manifest.json", manifest_str)

        with sqlite3.connect(matrix.sqlite_path, timeout=30.0) as conn:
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
                    str(ym_path),
                    str(mf_path),
                    "ready",
                    now,
                    now,
                ),
            )
            conn.commit()
        created_agents.append(cid)

    # 4. Refresh Page 2 HTML portal, Parquets, Drive sync, and GitHub/Codespaces Compose + K8s stack
    cp_rebuilder = svs.CrossProjectContainerRebuilder(forge)
    reb_df = cp_rebuilder.get_rebuilds_df()
    with sqlite3.connect(matrix.sqlite_path, timeout=30.0) as conn:
        import pandas as pd
        full_reb_df = pd.read_sql_query("SELECT * FROM cross_project_rebuilds ORDER BY target_type, container_or_cluster_id", conn)
    pq_local = matrix.local_root / "metadata" / "cross_project_rebuilds.parquet"
    full_reb_df.to_parquet(pq_local, index=False)
    if matrix.drive_root and matrix.drive_root.exists():
        shutil.copy2(pq_local, matrix.drive_root / "metadata" / "cross_project_rebuilds.parquet")
    portal_html = cp_rebuilder.export_standalone_portal_page(full_reb_df)

    matrix.sync_to_drive()
    forge._export_forge_parquets_and_sync()
    stack_res = scfg.generate_github_and_codespaces_deployment_stack(forge)

    # Ensure source_docs/ inside each cluster is also mirrored into /content/agy_github_backup_repo/.agents/containers/clusters/
    repo_clusters = Path("/content/agy_github_backup_repo/.agents/containers/clusters")
    for cl_dir in Path("/content/.agents/containers/clusters").iterdir():
        sd = cl_dir / "source_docs"
        if sd.is_dir():
            dest_sd = repo_clusters / cl_dir.name / "source_docs"
            dest_sd.mkdir(parents=True, exist_ok=True)
            for doc_f in sd.iterdir():
                if doc_f.is_file():
                    shutil.copy2(doc_f, dest_sd / doc_f.name)

    return {
        "new_clusters_added": created_clusters,
        "new_kernel_agents_added": created_agents,
        "extracted_companion_docs_count": len(extracted_companion_files) + len(backfilled_docs),
        "portal_html": portal_html,
        "deployment_stack": stack_res,
    }


if __name__ == "__main__":
    report = ingest_and_containerize_all_missing_drive_clusters()
    print(json.dumps(report, indent=2))
