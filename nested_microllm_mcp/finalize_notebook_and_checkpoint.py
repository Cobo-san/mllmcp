#!/usr/bin/env python3
"""Exports sanitized Rebuild + Section 7B Nested Micro-LLM notebook and runs zero-secret + persistence checks."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, "/content")

import synaptic_container_fleet_github as scfg
import synaptic_rebuild_persistence as srp
import synaptic_vault_sync


def main() -> None:
    # 1. Load clean 27-cell Section 00/0 + Disabled ETL Archive template from Drive 'Colab Notebooks/rebuild'
    base_nb = json.loads(Path("/content/drive/MyDrive/Colab Notebooks/rebuild").read_text(encoding="utf-8"))
    cells = base_nb["cells"]

    cells = [
        c
        for c in cells
        if "SECTION 7B: NESTED MICRO-LLM"
        not in ("".join(c.get("source", [])) if isinstance(c.get("source", []), list) else str(c.get("source", "")))
        and "## 7B. Nested Sub-1B Micro-LLM"
        not in ("".join(c.get("source", [])) if isinstance(c.get("source", []), list) else str(c.get("source", "")))
    ]

    insert_idx = len(cells)
    for i, c in enumerate(cells):
        src = "".join(c.get("source", [])) if isinstance(c.get("source", []), list) else str(c.get("source", ""))
        if "## 8. Final Save Checkpoint" in src:
            insert_idx = i
            break

    bt = "`"
    md_7b = {
        "cell_type": "markdown",
        "id": "sec7b_nested_microllm_md",
        "metadata": {"id": "sec7b_nested_microllm_md"},
        "source": [
            f"## 7B. Nested Sub-1B Micro-LLM & Termux-API Edge FastMCP Servers ({bt}01234 microllm{bt} Pin)\n",
            f"- **Edge MCP Node 1 ({bt}Moto G Play XT2271DL{bt}, 3 GB RAM)**: Stateless {bt}phone_mcp.py{bt} ({bt}termux-api{bt} FastMCP on {bt}:8000/mcp{bt}).\n",
            f"- **Edge MCP Node 2 ({bt}Motorola XT2615-1{bt}) & Sub-1B Worker**: Resident {bt}llama-server{bt} ({bt}qwen2.5-0.5b-instruct-q4_k_m.gguf{bt} on {bt}127.0.0.1:8080{bt}, {bt}-t 4 -c 1024 -np 1 --cache-type-k q8_0 --cache-type-v q8_0{bt}) + {bt}microllm_mcp.py{bt} ({bt}:8010/mcp{bt}).\n",
            f"- **Chromebook ({bt}Crostini{bt}) Nested Router**: {bt}nested_microllm_router_mcp.py{bt} ({bt}:8020/mcp{bt}) routes via {bt}route_intent{bt} first so sub-1B models only receive flat single-node tool schemas.\n",
            f"- **Termux:Boot Resilience**: {bt}start_edge_ai.sh{bt} ({bt}termux-wake-lock{bt} + watchdog loops) & {bt}install_termux_stack.sh{bt}.\n",
        ],
    }

    code_7b = {
        "cell_type": "code",
        "id": "sec7b_nested_microllm_code",
        "metadata": {"id": "sec7b_nested_microllm_code"},
        "execution_count": None,
        "outputs": [],
        "source": [
            "# === SECTION 7B: NESTED MICRO-LLM & TERMUX-API FASTMCP BUILDER + LOCAL MESH SMOKE TEST ===\n",
            "import subprocess, sys\n",
            "from pathlib import Path\n",
            "\n",
            '%pip install -q "mcp[cli]" fastmcp httpx\n',
            "\n",
            'MICROLLM_DIR = Path("/content/nested_microllm_mcp")\n',
            'if not MICROLLM_DIR.exists() and Path("/content/agy_github_backup_repo/nested_microllm_mcp").exists():\n',
            "    import shutil\n",
            '    shutil.copytree("/content/agy_github_backup_repo/nested_microllm_mcp", MICROLLM_DIR)\n',
            "\n",
            'print("=== 1. Forging & Syncing Nested Micro-LLM Skill, Model Container, Agents & Cluster ===")\n',
            'build_out = subprocess.run([sys.executable, str(MICROLLM_DIR / "build_nested_microllm_fleet.py")], capture_output=True, text=True, check=True)\n',
            "print(build_out.stdout)\n",
            "\n",
            'print("=== 2. Running End-to-End Local Nested FastMCP Mesh Smoke Test (:18000 / :18010 / :18020) ===")\n',
            'smoke_out = subprocess.run([sys.executable, str(MICROLLM_DIR / "test_mesh.py"), "--local-smoke"], capture_output=True, text=True, check=True)\n',
            "print(smoke_out.stdout)\n",
        ],
    }

    cells.insert(insert_idx, md_7b)
    cells.insert(insert_idx + 1, code_7b)

    targets = [
        Path("/content/drive/MyDrive/Untitled2.ipynb"),
        Path("/content/agy_github_backup_repo/Synaptic_3Way_Matrix_Rebuild.ipynb"),
        Path("/content/drive/MyDrive/3way matrix/github_codespaces_fleet/Synaptic_3Way_Matrix_Rebuild.ipynb"),
    ]
    exported = [scfg.export_sanitized_notebook_ipynb(cells, t) for t in targets]

    # 2. Mirror /content/nested_microllm_mcp into Drive agy_backups & repo
    repo_dir = Path("/content/agy_github_backup_repo")
    drive_backup_dir = Path("/content/drive/MyDrive/3way matrix/agy_backups")
    for dest_root in (repo_dir / "nested_microllm_mcp", drive_backup_dir / "nested_microllm_mcp"):
        dest_root.mkdir(parents=True, exist_ok=True)
        for p in Path("/content/nested_microllm_mcp").iterdir():
            if p.is_file():
                shutil.copy2(p, dest_root / p.name)

    # Also mirror updated .agents/skills/nested-microllm-edge-mcp into Drive agy_backups/.agents/skills/
    agy_skills_backup = drive_backup_dir / ".agents" / "skills" / "nested-microllm-edge-mcp"
    if agy_skills_backup.exists():
        shutil.rmtree(agy_skills_backup)
    shutil.copytree("/content/.agents/skills/nested-microllm-edge-mcp", agy_skills_backup)

    # 3. Persist .md Memory, .json Metadata, and .dat Save Ledger Checkpoint
    ledger = srp.SynapticPersistenceLedger()
    mem_path = ledger.save_markdown_memory(
        slug="01234-microllm-nested-mcp-servers-pin",
        title="01234 MicroLLM — Nested Sub-1B llama.cpp & Termux-API FastMCP Mesh",
        tags=["01234-microllm", "fastmcp", "termux-api", "llama-cpp", "tailscale", "crostini", "sub-1b"],
        markdown_body=(
            "## Pinned Nested Micro-LLM FastMCP Stack (`01234 microllm`)\n"
            "- **Scripts Directory**: `/content/nested_microllm_mcp/` (mirrored to `.agents/skills/nested-microllm-edge-mcp/scripts/`, `agy_github_backup_repo/nested_microllm_mcp/`, and Google Drive `3way matrix`).\n"
            "- **Edge MCP Node 1 (`Moto G Play XT2271DL`, 3 GB RAM)**: Stateless `phone_mcp.py` (`:8000/mcp` Streamable HTTP; 0 MB model weights).\n"
            "- **Edge MCP Node 2 (`Motorola XT2615-1`) & Sub-1B Worker**: `llama-server` (`qwen2.5-0.5b-instruct-q4_k_m.gguf` on `127.0.0.1:8080`, `-t 4 -c 1024 -np 1 --cache-type-k q8_0 --cache-type-v q8_0`) wrapped by `microllm_mcp.py` (`:8010/mcp` — `route_intent`, `condense_notification`, `draft_tool_args`).\n"
            "- **Crostini Nested Router**: `nested_microllm_router_mcp.py` (`:8020/mcp`) classifies intent first via `microllm_mcp` and invokes only the single target MCP node to prevent sub-1B schema bloat.\n"
            "- **Termux:Boot Watchdog**: `start_edge_ai.sh` (`termux-wake-lock` + 10s restart loops) & `install_termux_stack.sh`.\n"
            "- **Quantized Sub-1B Guidance**: Customize quantized MCP server wrappers (`llama-server` + `q8_0` KV cache + `Q4_K_M`/`Q5_K_M` off-the-shelf 0.5B–0.8B GGUF now), then QLoRA fine-tune on 3-Way Matrix SFT logs later."
        ),
    )

    meta_payload = {
        "pin_id": "01234-microllm",
        "scripts": sorted(str(p) for p in Path("/content/nested_microllm_mcp").glob("*")),
        "skill_slug": "nested-microllm-edge-mcp",
        "knowledge_slug": "01234-microllm-nested-mcp-pin",
        "model_container_id": "ctr-local-microllm-qwen25-05b-llama-cpp",
        "agent_container_ids": [
            "ctr-agent-termux-phone-edge-mcp",
            "ctr-agent-microllm-llama-worker-mcp",
            "ctr-agent-nested-microllm-crostini-router",
        ],
        "cluster_id": "cluster-dual-motorola-crostini-nested-microllm",
        "exported_notebooks": exported,
    }
    meta_path = ledger.save_json_metadata(
        filename="nested_microllm_mcp_pin_manifest.json",
        payload=meta_payload,
        component="nested_microllm_mcp",
        summary="Persisted 01234 microllm nested FastMCP scripts, containers, cluster, and sanitized notebooks",
    )

    # Copy updated memory/metadata/logs into agy_github_backup_repo before secret audit & git bundle
    for sub in ("memory", "metadata", "logs"):
        src_sub = Path("/content") / sub
        dst_sub = repo_dir / sub
        dst_sub.mkdir(parents=True, exist_ok=True)
        for f in src_sub.iterdir():
            if f.is_file():
                shutil.copy2(f, dst_sub / f.name)

    secret_audit = scfg.verify_zero_secrets_in_repo(repo_dir)
    if not secret_audit["clean"]:
        raise RuntimeError(f"Zero-secret scan failed: {secret_audit}")

    # Commit into local backup git repo and update Drive bundle
    subprocess.run(["git", "add", "-A"], cwd=repo_dir, check=True)
    status = subprocess.run(["git", "status", "--porcelain"], cwd=repo_dir, capture_output=True, text=True, check=True)
    if status.stdout.strip():
        subprocess.run(
            ["git", "commit", "-m", "feat(microllm-mcp): add 01234 nested sub-1B llama.cpp & Termux-API FastMCP stack + sanitized notebook"],
            cwd=repo_dir,
            check=True,
        )
    bundle_path = Path("/content/drive/MyDrive/3way matrix/github_repo_bundle/agy_customizations.bundle")
    bundle_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "bundle", "create", str(bundle_path), "--all"], cwd=repo_dir, check=True)

    chain_verify = ledger.verify_dat_chain()
    print(
        json.dumps(
            {
                "memory_md": str(mem_path),
                "metadata_json": str(meta_path),
                "exported_notebooks": exported,
                "zero_secret_audit": secret_audit,
                "dat_chain_verification": chain_verify,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
