#!/usr/bin/env python3
"""Master End-to-End Session, Cross-Project Container Fleet, Nested Micro-LLM MCP & Repo Rebuilder.

Executes and verifies EVERY rebuild pipeline in one deterministic run:
  1. `restore_colab_session.sh` & `synaptic_rebuild_persistence.mount_and_rebuild_session(auto_mount_drive=False)`
  2. `SynapticAbilityForge.bootstrap_full_ecosystem()` (10 core abilities, default cloud/hybrid model containers & core clusters)
  3. `CrossProjectContainerRebuilder.rebuild_all_cross_project_containers()` (all 9 cross-project local GGUF/vLLM models, 6 external clusters & Page 2 HTML portal)
  4. `synaptic_container_fleet_github.containerize_all_remaining_drive_assets(forge)` (Codestral-22B, Qwen2.5-Coder-7B, Gemma-4-31B, Intel oneMKL Router, 12 standalone Drive agents, Cobo Mirror Ring & 7-Microservice Golden Stack)
  5. `build_nested_microllm_fleet.build_and_persist_nested_microllm_stack()` (`01234 microllm` pin: `phone_mcp.py`, `microllm_mcp.py`, `nested_microllm_router_mcp.py`, `start_edge_ai.sh`, sub-1B `llama-server` container, 3 FastMCP agent containers, and dual-Motorola + Crostini cluster)
  6. `generate_github_and_codespaces_deployment_stack(forge)` (`/content/agy_github_backup_repo` complete Docker Compose, Kubernetes `k8s/synaptic-containers-fleet.yaml`, `containers-catalog.yaml`, `.devcontainer/`, GitHub Actions CI, and `restore_colab_session.sh` updated to restore `nested_microllm_mcp/`)
  7. Full verification suite (`run_codespaces_smoke_test.sh` + `smoke_refine_rebuild.py --log-dat` + DuckDB/SQLite row-count audit + zero-secret audit + `.dat` hash-chain audit)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

sys.path.insert(0, "/content")
sys.path.insert(0, "/content/nested_microllm_mcp")

import duckdb

from build_nested_microllm_fleet import build_and_persist_nested_microllm_stack
from synaptic_ability_forge import SynapticAbilityForge
import synaptic_container_fleet_github as scfg
from synaptic_matrix_brain import PersistentSynapticMatrix, VectorizationEngine
import synaptic_rebuild_persistence as srp
from synaptic_vault_sync import CrossProjectContainerRebuilder


def upgrade_restore_colab_session_scripts() -> list[str]:
    """Ensures restore_colab_session.sh restores .agents, engine/*.py, AND nested_microllm_mcp/*."""
    script_text = (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        'BACKUP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n'
        "mkdir -p ~/.gemini/config /content/.agents /content/nested_microllm_mcp\n"
        '[ -f "$BACKUP_DIR/mcp_config.json" ] && cp -f "$BACKUP_DIR/mcp_config.json" ~/.gemini/config/mcp_config.json\n'
        '[ -f "$BACKUP_DIR/AGENTS.md" ] && cp -f "$BACKUP_DIR/AGENTS.md" /content/AGENTS.md\n'
        '[ -d "$BACKUP_DIR/.agents" ] && cp -rf "$BACKUP_DIR/.agents/." /content/.agents/\n'
        'if compgen -G "$BACKUP_DIR/engine/*.py" > /dev/null; then\n'
        '  cp -rf "$BACKUP_DIR/engine/"*.py /content/\n'
        "fi\n"
        'if [ -d "$BACKUP_DIR/nested_microllm_mcp" ]; then\n'
        '  cp -rf "$BACKUP_DIR/nested_microllm_mcp/." /content/nested_microllm_mcp/\n'
        "  chmod +x /content/nested_microllm_mcp/*.py /content/nested_microllm_mcp/*.sh 2>/dev/null || true\n"
        "fi\n"
        'echo "Restored Antigravity skills, plugins, containers, nested_microllm_mcp, mcp_config.json, and Synaptic Matrix engine!"\n'
    )
    targets = [
        Path("/content/agy_github_backup_repo/restore_colab_session.sh"),
        Path("/content/drive/MyDrive/3way matrix/agy_backups/restore_colab_session.sh"),
    ]
    written = []
    for t in targets:
        if t.parent.exists():
            t.write_text(script_text, encoding="utf-8")
            os.chmod(t, 0o755)
            written.append(str(t))
    return written


def run_master_rebuild_and_verify() -> dict:
    # 1. Session rebuild & hydration check
    session_state = srp.mount_and_rebuild_session(auto_mount_drive=False)

    # 2. Hydrate Matrix + Vectorizer + Forge
    drive_root = Path("/content/drive/MyDrive/3way matrix")
    matrix = PersistentSynapticMatrix(
        local_root=Path("/content/3way_matrix_local"),
        drive_matrix_root=drive_root,
    )
    vectorizer = VectorizationEngine(backend="local_minilm")
    forge = SynapticAbilityForge(matrix=matrix, vectorizer=vectorizer)

    # 3. Core 10 abilities + default containers + Cross-Project 9 models & 6 clusters + Page 2 HTML portal
    core_boot = forge.bootstrap_full_ecosystem()
    cp_rebuilder = CrossProjectContainerRebuilder(forge)
    cp_report = cp_rebuilder.rebuild_all_cross_project_containers()

    # 4. Remaining Drive assets + Nested Micro-LLM (`01234 microllm`) skill, knowledge, model container, 3 agent containers & cluster + full repo stack
    nested_report = build_and_persist_nested_microllm_stack()

    # 5. Upgrade restore_colab_session.sh & sync engine/*.py into Drive agy_backups & repo
    repo_dir = Path("/content/agy_github_backup_repo")
    for eng_dir in (repo_dir / "engine", drive_root / "agy_backups" / "engine"):
        eng_dir.mkdir(parents=True, exist_ok=True)
        for py in Path("/content").glob("*.py"):
            shutil.copy2(py, eng_dir / py.name)

    restore_scripts = upgrade_restore_colab_session_scripts()

    # Test restore_colab_session.sh execution directly
    restore_test = subprocess.run(
        ["bash", str(repo_dir / "restore_colab_session.sh")],
        capture_output=True,
        text=True,
        check=True,
    )

    # Copy Page 2 HTML portal into repo & synaptic vault bridge
    portal_local = Path("/content/local_and_project_containers_page.html")
    if portal_local.exists():
        (repo_dir / "pages").mkdir(parents=True, exist_ok=True)
        shutil.copy2(portal_local, repo_dir / "pages" / portal_local.name)
        bridge_docs = Path("/content/drive/MyDrive/synaptic vault bridge/docs_and_ai_chats")
        if bridge_docs.exists():
            shutil.copy2(portal_local, bridge_docs / portal_local.name)

    # Re-run finalize_notebook_and_checkpoint.py so mllmcp.ipynb + all mirrors + git bundle are up to date
    fin_proc = subprocess.run(
        [sys.executable, "/content/nested_microllm_mcp/finalize_notebook_and_checkpoint.py"],
        capture_output=True,
        text=True,
        check=True,
    )
    fin_report = json.loads(fin_proc.stdout)

    # Re-run Codespaces + Nested Micro-LLM Smoke Test & SFT Refiner
    smoke_sh = subprocess.run(
        ["bash", str(repo_dir / "scripts" / "run_codespaces_smoke_test.sh")],
        capture_output=True,
        text=True,
        check=True,
    )

    # Audit SQLite & DuckDB Parquet counts
    with sqlite3.connect(matrix.sqlite_path, timeout=30.0) as conn:
        sqlite_counts = {
            tbl: conn.execute(f"SELECT count(*) FROM {tbl}").fetchone()[0]
            for tbl in (
                "chunks",
                "abilities_registry",
                "forged_entities",
                "model_containers",
                "agent_containers",
                "agent_cluster_containers",
                "cross_project_rebuilds",
            )
        }

    parquet_counts = {}
    for pq in sorted((matrix.local_root / "metadata").glob("*.parquet")):
        parquet_counts[pq.name] = duckdb.sql(f"SELECT count(*) FROM '{pq}'").fetchone()[0]

    container_dirs = {
        "models": sorted(p.name for p in Path("/content/.agents/containers/models").iterdir() if p.is_dir()),
        "agents": sorted(p.name for p in Path("/content/.agents/containers/agents").iterdir() if p.is_dir()),
        "clusters": sorted(p.name for p in Path("/content/.agents/containers/clusters").iterdir() if p.is_dir()),
    }

    ledger = srp.SynapticPersistenceLedger()
    summary_payload = {
        "session_hydration_ok": bool(session_state.get("drive_mounted")),
        "restore_script_tested": restore_test.stdout.strip(),
        "restore_scripts_updated": restore_scripts,
        "cross_project_rebuild": cp_report,
        "deployment_stack": nested_report["deployment_stack"],
        "sqlite_table_counts": sqlite_counts,
        "parquet_table_counts": parquet_counts,
        "container_Counts": {k: len(v) for k, v in container_dirs.items()},
        "container_ids": container_dirs,
        "smoke_test_passed": "All Smoke Tests Passed" in smoke_sh.stdout,
        "zero_secret_audit": fin_report["zero_secret_audit"],
        "dat_chain_verification": ledger.verify_dat_chain(),
    }
    ledger.save_json_metadata(
        filename="master_rebuild_and_container_fleet_audit.json",
        payload=summary_payload,
        component="master_rebuild_all",
        summary=(
            f"Verified all rebuild scripts & full fleet: {len(container_dirs['models'])} model containers, "
            f"{len(container_dirs['agents'])} agent containers, {len(container_dirs['clusters'])} clusters"
        ),
    )
    summary_payload["dat_chain_verification"] = ledger.verify_dat_chain()
    return summary_payload


if __name__ == "__main__":
    out = run_master_rebuild_and_verify()
    print(json.dumps(out, indent=2))
