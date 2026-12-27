#!/usr/bin/env python3
"""Builder & Persistence Script for Nested Micro-LLM & Termux-API FastMCP Servers.

1. Copies all 6 production scripts from `/content/nested_microllm_mcp/` into:
   - `/content/.agents/skills/nested-microllm-edge-mcp/scripts/`
   - `/content/drive/MyDrive/3way matrix/forge/skills/nested-microllm-edge-mcp/scripts/`
   - `/content/agy_github_backup_repo/nested_microllm_mcp/`
2. Forges, vectorizes, and persists into the 3-Way Matrix (`matrix_metadata.sqlite` + `embeddings.npy` + Zstd Parquets + `append_ledger.jsonl`):
   - Skill: `nested-microllm-edge-mcp`
   - Knowledge Card: `01234-microllm-dual-phone-crostini-pin` (full pinned architecture & comparison matrix)
   - Model Container: `ctr-local-microllm-qwen25-05b-llama-cpp` (`llama-server` sub-1B GGUF worker on port 8080, `-t 4 -c 1024 -np 1 --cache-type-k q8_0 --cache-type-v q8_0`)
   - Agent Specs & Containers:
     * `termux-phone-edge-mcp-agent` (`ctr-agent-termux-phone-edge-mcp`, port 8000)
     * `microllm-llama-worker-mcp-agent` (`ctr-agent-microllm-llama-worker-mcp`, port 8010)
     * `nested-microllm-crostini-router-agent` (`ctr-agent-nested-microllm-crostini-router`, port 8020)
   - Multi-Agent Cluster Container: `cluster-dual-motorola-crostini-nested-microllm` (XT2271DL + XT2615-1 + Crostini + Synaptic Kernel)
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sqlite3
import sys

sys.path.insert(0, "/content")

from synaptic_ability_forge import SynapticAbilityForge
import synaptic_container_fleet_github as scfg
from synaptic_matrix_brain import PersistentSynapticMatrix, VectorizationEngine


SRC_DIR = Path("/content/nested_microllm_mcp")
DRIVE_ROOT = Path("/content/drive/MyDrive/3way matrix")
REPO_DIR = Path("/content/agy_github_backup_repo")


def build_and_persist_nested_microllm_stack() -> dict:
    matrix = PersistentSynapticMatrix(
        local_root=Path("/content/3way_matrix_local"),
        drive_matrix_root=DRIVE_ROOT,
    )
    vectorizer = VectorizationEngine(backend="local_minilm")
    forge = SynapticAbilityForge(matrix=matrix, vectorizer=vectorizer)

    # Ensure baseline core abilities, default containers, and Drive container fleet are hydrated in SQLite
    forge.bootstrap_full_ecosystem()
    scfg.containerize_all_remaining_drive_assets(forge)

    # 1. Forge `nested-microllm-edge-mcp` Skill
    skill_body = (
        "Builds, deploys, and verifies **Nested Micro-LLM & Termux-API FastMCP Servers** across dual Android edge "
        "phones (`Moto G Play XT2271DL` 3 GB RAM + `Motorola XT2615-1`) and `ChromeOS (Crostini)` over Tailscale.\n\n"
        "## Architecture & Node Split\n"
        "1. **Edge MCP Node 1 (`XT2271DL`, 3 GB RAM)**: Runs `phone_mcp.py` (`termux-api` FastMCP on `:8000/mcp` — battery, Wi-Fi, clipboard, notifications, toast, TTS, wake-lock).\n"
        "2. **Edge MCP Node 2 (`XT2615-1`) & Sub-1B Worker**: Runs `llama-server` (`qwen2.5-0.5b-instruct-q4_k_m.gguf` on `127.0.0.1:8080`, `-t 4 -c 1024 -np 1 --cache-type-k q8_0 --cache-type-v q8_0`) wrapped by `microllm_mcp.py` (`:8010/mcp` — `route_intent`, `condense_notification`, `draft_tool_args`).\n"
        "3. **Chromebook (`Crostini`) Nested Router**: Runs `nested_microllm_router_mcp.py` (`:8020/mcp`) + Chrome Bridge so sub-1B models only receive flat schemas for the routed node.\n"
        "4. **Termux:Boot Resilience**: `~/.termux/boot/start_edge_ai.sh` acquires `termux-wake-lock` and supervises `llama-server`, `phone_mcp.py`, and `microllm_mcp.py`.\n\n"
        "## Scripts Included (`scripts/`)\n"
        "- `phone_mcp.py` — Termux-API FastMCP server (`:8000/mcp`)\n"
        "- `microllm_mcp.py` — `llama-server` OpenAI JSON-mode FastMCP wrapper (`:8010/mcp`)\n"
        "- `nested_microllm_router_mcp.py` — Nested MCP-to-MCP router (`:8020/mcp`)\n"
        "- `start_edge_ai.sh` — `Termux:Boot` wake-lock & watchdog supervisor\n"
        "- `install_termux_stack.sh` — One-shot Termux venv & package installer\n"
        "- `test_mesh.py` — Deterministic Tailscale & `--local-smoke` mesh verifier"
    )
    helper_code = (SRC_DIR / "test_mesh.py").read_text(encoding="utf-8")
    skill_res = forge.create_entity(
        entity_type="skill",
        name="nested-microllm-edge-mcp",
        description="Builds and orchestrates nested sub-1B llama.cpp Micro-LLM FastMCP servers, Termux-API phone edge MCPs, Termux:Boot watchdogs, and Crostini Tailscale mesh routers.",
        body=skill_body,
        primary_category="mcp",
        extra_categories=["skills", "models", "clusters", "automation"],
        helper_script=helper_code,
        ingest_matrix=True,
    )

    # Copy all 6 scripts into the forged skill's scripts/ folder (local + Drive + GitHub backup repo)
    skill_scripts_local = Path("/content/.agents/skills/nested-microllm-edge-mcp/scripts")
    skill_scripts_drive = DRIVE_ROOT / "forge" / "skills" / "nested-microllm-edge-mcp" / "scripts"
    repo_nested_dir = REPO_DIR / "nested_microllm_mcp"
    for dest in (skill_scripts_local, skill_scripts_drive, repo_nested_dir):
        dest.mkdir(parents=True, exist_ok=True)
        for item in SRC_DIR.iterdir():
            if item.is_file():
                shutil.copy2(item, dest / item.name)

    # 2. Forge Pinned Knowledge Card (`01234 microllm`)
    pin_body = (
        "## Saved Pin: `01234 microllm` (Dual Motorola Phones + Crostini Nested Micro-LLM MCP Mesh)\n\n"
        "### 1. Mobile MCP Approach Comparison\n"
        "- **Termux-API**: Low friction (F-Droid `Termux` + `Termux:API`), no root, ideal for battery/Wi-Fi telemetry, clipboard sync, SMS, TTS/STT, notifications, and custom Python/shell scripts. Requires `termux-wake-lock` + battery Unrestricted.\n"
        "- **ADB**: Full system control (`uiautomator dump`, intents, taps/swipes, logcat), best layered selectively with whitelisted commands.\n"
        "- **Android Accessibility Service**: Native Kotlin/Java service for always-on low-latency UI tree reading & tapping.\n\n"
        "### 2. Sub-1B Inference Engine Selection (`llama-server` vs Ollama vs ONNX Runtime)\n"
        "- **Winner for Termux 3 GB RAM**: `llama-server` (`llama.cpp`) — ~30–60 MB overhead above GGUF weights, instant `--mmap` cold-start, pinned performance threads (`-t 4`), capped context (`-c 1024`), single slot (`-np 1`), quantized KV cache (`--cache-type-k q8_0 --cache-type-v q8_0`).\n\n"
        "### 3. Pinned Ports & Endpoints (Streamable HTTP FastMCP)\n"
        "- `127.0.0.1:8080/v1/chat/completions` — `llama-server` (`qwen2.5-0.5b-instruct-q4_k_m.gguf`)\n"
        "- `0.0.0.0:8000/mcp` — `phone_mcp.py` (`Android-Edge-Node` on `XT2271DL` & `XT2615-1`)\n"
        "- `0.0.0.0:8010/mcp` — `microllm_mcp.py` (`MicroLLM-Workers`: `route_intent`, `condense_notification`, `draft_tool_args`)\n"
        "- `0.0.0.0:8020/mcp` — `nested_microllm_router_mcp.py` (`Nested-MicroLLM-Synaptic-Router` on Crostini / Cloud)\n"
        "- `~/.termux/boot/start_edge_ai.sh` — Wake-lock + auto-restart watchdog loops."
    )
    pin_res = forge.create_entity(
        entity_type="knowledge",
        name="01234-microllm-nested-mcp-pin",
        description="Pinned architecture and scripts for 01234 microllm: dual Motorola Tailscale Termux-API MCP edge servers, llama-server sub-1B Micro-LLM FastMCP workers, Termux:Boot watchdog, and Crostini router.",
        body=pin_body,
        primary_category="knowledge",
        extra_categories=["mcp", "models", "clusters", "automation"],
        metadata={"pin_title": "01234 microllm", "source_date": "2026-12-25T23:44:00Z"},
        ingest_matrix=True,
    )

    # 3. Create Sub-1B `llama-server` Model Container (`ctr-local-microllm-qwen25-05b-llama-cpp`)
    model_ctr_spec = {
        "container_id": "ctr-local-microllm-qwen25-05b-llama-cpp",
        "model_id": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
        "display_name": "Sub-1B Micro-LLM llama-server Edge Worker (Qwen2.5-0.5B Q4_K_M)",
        "provider": "local-llama-cpp-termux-or-docker",
        "modality": "text,json-routing",
        "context_window": 1024,
        "thinking_levels": ["strict_json_micro_expert"],
        "base_image": "ghcr.io/ggerganov/llama.cpp:server",
        "port": 8080,
        "gpu_required": 0,
        "cpu_limit": "4.0",
        "memory_limit": "768m",
        "fallback_model_id": "gemini-4-hydrogen",
        "api_mode": "v1/chat/completions+json_object",
        "status": "ready",
        "metadata": {
            "launch_flags": "-t 4 -c 1024 -np 1 --cache-type-k q8_0 --cache-type-v q8_0",
            "target_devices": ["Motorola XT2615-1", "Moto G Play XT2271DL", "Crostini", "Cloud VM"],
            "pin_id": "01234-microllm",
        },
    }
    model_ctr_res = forge.create_model_container(model_ctr_spec, ingest_matrix=True)

    # 4. Register the 3 Nested MCP Server Agents & Dedicated Runnable Docker Containers
    nested_agents = [
        {
            "slug": "termux-phone-edge-mcp-agent",
            "container_id": "ctr-agent-termux-phone-edge-mcp",
            "display_name": "Android Termux-API Edge FastMCP Server (XT2271DL / XT2615-1)",
            "role": "Stateless Hardware Telemetry, Clipboard, Notification, Toast & TTS FastMCP Host",
            "script_name": "phone_mcp.py",
            "bound_model": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
            "fallback_model": "gemini-4-hydrogen",
            "port": 8000,
        },
        {
            "slug": "microllm-llama-worker-mcp-agent",
            "container_id": "ctr-agent-microllm-llama-worker-mcp",
            "display_name": "Micro-LLM Mixture-of-Small-Experts FastMCP Worker",
            "role": "Strict-JSON Intent Router, Alert Condenser & Tool-Arg Extractor over llama-server",
            "script_name": "microllm_mcp.py",
            "bound_model": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
            "fallback_model": "gemini-4-hydrogen",
            "port": 8010,
        },
        {
            "slug": "nested-microllm-crostini-router-agent",
            "container_id": "ctr-agent-nested-microllm-crostini-router",
            "display_name": "Crostini Nested Micro-LLM MCP Router & Synaptic Kernel Relay",
            "role": "Zero-Schema-Bloat Nested MCP Dispatcher across Dual Phones, ChromeOS DOM & 3-Way Matrix",
            "script_name": "nested_microllm_router_mcp.py",
            "bound_model": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
            "fallback_model": "gemini-helium",
            "port": 8020,
        },
    ]

    scfg._ensure_agent_containers_table(matrix.sqlite_path)
    created_agent_ctrs = []
    for ag in nested_agents:
        forge.create_entity(
            entity_type="agent",
            name=ag["slug"],
            description=f"{ag['display_name']} — {ag['role']}",
            body=(
                f"Runs `{ag['script_name']}` on Streamable HTTP port `{ag['port']}` (`/mcp`) as part of the "
                f"`01234 microllm` nested Micro-LLM MCP mesh."
            ),
            primary_category="agents",
            extra_categories=["mcp", "clusters", "models"],
            metadata={
                "model": ag["bound_model"],
                "fallback_model": ag["fallback_model"],
                "skills": ["nested-microllm-edge-mcp", "skill-creator"],
                "mcp_servers": ["Android-Edge-Node", "MicroLLM-Workers", "Nested-MicroLLM-Synaptic-Router"],
            },
            ingest_matrix=True,
        )

        cid = ag["container_id"]
        script_src = (SRC_DIR / ag["script_name"]).read_text(encoding="utf-8")
        dockerfile = (
            "FROM python:3.12-slim\n"
            f'LABEL synaptic.container_id="{cid}" synaptic.agent_slug="{ag["slug"]}"\n'
            "WORKDIR /app\n"
            'RUN pip install --no-cache-dir "mcp[cli]" fastmcp httpx\n'
            "COPY entrypoint.py container_manifest.json agent_container.yaml /app/\n"
            f'ENV MCP_PORT="{ag["port"]}" MCP_TRANSPORT="http" MCP_HOST="0.0.0.0"\n'
            f"EXPOSE {ag['port']}\n"
            'CMD ["python3", "/app/entrypoint.py"]\n'
        )
        agent_yaml = (
            f"container_id: {cid}\n"
            f"agent_slug: {ag['slug']}\n"
            f"display_name: {json.dumps(ag['display_name'])}\n"
            f"role: {json.dumps(ag['role'])}\n"
            f"port: {ag['port']}\n"
            "transport: streamable-http\n"
            f"endpoint: http://0.0.0.0:{ag['port']}/mcp\n"
            f"bound_model: {ag['bound_model']}\n"
            f"fallback_model: {ag['fallback_model']}\n"
        )
        manifest_obj = {
            **ag,
            "transport": "http",
            "endpoint_path": "/mcp",
            "pin_id": "01234-microllm",
        }
        manifest_str = json.dumps(manifest_obj, indent=2)

        df_path, _ = forge._mirror_to_forge_stores(f"containers/agents/{cid}/Dockerfile", dockerfile)
        forge._mirror_to_forge_stores(f"containers/agents/{cid}/Dockerfile.codespaces", dockerfile)
        forge._mirror_to_forge_stores(f"containers/agents/{cid}/entrypoint.py", script_src)
        ym_path, _ = forge._mirror_to_forge_stores(f"containers/agents/{cid}/agent_container.yaml", agent_yaml)
        mf_path, _ = forge._mirror_to_forge_stores(f"containers/agents/{cid}/container_manifest.json", manifest_str)

        now = scfg.utc_now()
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
                    ag["slug"],
                    ag["display_name"],
                    ag["role"],
                    "01234 microllm Nested Edge Mesh",
                    f"nested_microllm_mcp/{ag['script_name']}",
                    ag["bound_model"],
                    ag["fallback_model"],
                    int(ag["port"]),
                    str(df_path),
                    str(ym_path),
                    str(mf_path),
                    "ready",
                    now,
                    now,
                ),
            )
            conn.commit()
        created_agent_ctrs.append(cid)

    # 5. Create Multi-Agent Cluster Container (`cluster-dual-motorola-crostini-nested-microllm`)
    cluster_spec = {
        "cluster_id": "cluster-dual-motorola-crostini-nested-microllm",
        "display_name": "01234 MicroLLM — Dual Motorola Tailscale Edge + Crostini Nested FastMCP Cluster",
        "topology": "tailscale-nested-microllm-router-mesh",
        "coordinator_model_container": "ctr-local-microllm-qwen25-05b-llama-cpp",
        "worker_model_containers": [
            "ctr-local-microllm-qwen25-05b-llama-cpp",
            "ctr-model-gemini-helium",
            "ctr-model-synaptic-brain-net",
        ],
        "agents_roster": [
            {
                "name": "xt2271dl-phone-edge-mcp",
                "role": "Edge MCP Node 1 (Moto G Play 3GB Termux-API :8000/mcp)",
                "model": "stateless-termux-api",
            },
            {
                "name": "xt2615-1-phone-and-microllm-mcp",
                "role": "Edge MCP Node 2 + llama-server Sub-1B FastMCP Worker (:8000/mcp & :8010/mcp)",
                "model": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
            },
            {
                "name": "crostini-nested-mcp-router",
                "role": "Chromebook Nested MCP Router + Chrome Bridge (:8020/mcp)",
                "model": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
            },
            {
                "name": "synaptic-kernel-matrix-store",
                "role": "Persistent DuckDB/SQLite WAL + Vector + .dat Ledger Node",
                "model": "synaptic-self-healing-net-v1",
            },
        ],
        "mcp_endpoints": [
            "http://<tailscale-xt2271dl>:8000/mcp",
            "http://<tailscale-xt2615-1>:8000/mcp",
            "http://<tailscale-xt2615-1>:8010/mcp",
            "http://127.0.0.1:8020/mcp",
        ],
        "mounted_volumes": ["/content/drive/MyDrive/3way matrix:/matrix:rw"],
        "network_bus": "tailscale_synaptic_microllm_mesh",
        "replicas": 4,
        "status": "active",
        "metadata": {"pin_id": "01234-microllm", "transport": "streamable-http"},
    }
    cluster_res = forge.create_agent_cluster_container(cluster_spec, ingest_matrix=True)

    # Sync all stores & regenerate GitHub / Codespaces Compose + K8s YAMLs
    matrix.sync_to_drive()
    forge._export_forge_parquets_and_sync()
    stack_res = scfg.generate_github_and_codespaces_deployment_stack(forge)

    return {
        "skill": skill_res,
        "pinned_knowledge": pin_res,
        "model_container": model_ctr_res,
        "agent_containers": created_agent_ctrs,
        "cluster_container": cluster_res,
        "deployment_stack": stack_res,
    }


if __name__ == "__main__":
    summary = build_and_persist_nested_microllm_stack()
    print(json.dumps(summary, indent=2))
