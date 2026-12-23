---
name: colab-rebuild-and-github-sync
description: >-
  Rebuilds ephemeral Colab sessions from Google Drive, hydrates 3-Way Matrix
  SQLite/Parquet/blobs, logs saves to .md/.json/.dat, containerizes all Drive
  models/agents/clusters with Docker Compose/K8s YAMLs and Codespaces metadata,
  and pushes zero-secret updates (including sanitized .ipynb notebooks) to GitHub.
---

# Colab Session Rebuild, Container Fleet & Zero-Secret GitHub/Codespaces Sync

Use this skill when resuming a Colab session, saving checkpoints to `.md`/`.json`/`.dat`, containerizing discovered Drive models/agents/clusters, or publishing containers and notebooks to GitHub (`https://github.com/ItsaFugazi/rebuild.git`) for GitHub Codespaces.

## 1. Cold-Start Mount & Session Hydration (Section 0)
1. Ensure `/content/drive` is mounted via the labeled **Section 0** cell at the top of the notebook (`drive.mount('/content/drive')` requires browser auth if unmounted).
2. Run `synaptic_rebuild_persistence.mount_and_rebuild_session(auto_mount_drive=False)` to:
   - Restore `.agents/`, `mcp_config.json`, and engine modules (`drive_skills_etl.py`, `synaptic_matrix_brain.py`, `synaptic_ability_forge.py`, `synaptic_vault_sync.py`, `synaptic_container_fleet_github.py`) without clobbering newer `/content/*.py` files.
   - Hydrate `/content/3way_matrix_local` from `/content/drive/MyDrive/3way matrix` (skipping `-wal`/`-shm` SQLite sidecars and rehydrating `raw/blobs/` from `raw_chunks.parquet`).
   - Seed/sync `/content/memory/*.md`, `/content/metadata/*.json`, and `/content/logs/synaptic_save_ledger.dat`.

## 2. Containerize All Drive Models, Standalone Agents & Clusters
1. Register core + cross-project + remaining Drive assets using `synaptic_container_fleet_github.containerize_all_remaining_drive_assets(forge)`:
   - **Models** -> `.agents/containers/models/<cid>/` (`Dockerfile`, `Dockerfile.codespaces`, `entrypoint.py`, `model_container.yaml`, `container_manifest.json`)
   - **Standalone Agents** -> `.agents/agents/<slug>.json` + `.agents/containers/agents/<cid>/` (`Dockerfile`, `entrypoint.py`, `agent_container.yaml`, `container_manifest.json`)
   - **Multi-Agent Clusters** -> `.agents/containers/clusters/<clid>/` (`docker-compose.cluster.yml`, `cluster_manifest.json`)
2. Deduplicate SQLite container tables on `container_id` / `cluster_id` and export synced Parquet mirrors (`model_containers.parquet`, `agent_containers.parquet`, `agent_cluster_containers.parquet`, `cross_project_rebuilds.parquet`).

## 3. Generate Codespaces, Docker Compose, Kubernetes & Build Scripts
Run `synaptic_container_fleet_github.generate_github_and_codespaces_deployment_stack(forge)` to build and YAML/JSON-validate in `/content/agy_github_backup_repo`:
- `docker-compose.yml` (profiles: `cloud-models`, `local-models`, `agents`, `models`, `all`)
- `containers-catalog.yaml` & `k8s/synaptic-containers-fleet.yaml`
- `scripts/build_all_containers.sh` (`--gpu`, `--push`, `--up <profile>`, `--cluster <id>`)
- `.devcontainer/devcontainer.json` & `.devcontainer/codespaces_metadata.json`
- `.github/workflows/build-and-publish-containers.yml`

## 4. Export Sanitized Notebook & Push Zero-Secret Commit to GitHub
1. Inspect live notebook cells (`get_cells` with `includeOutputs: false`); remove or rewrite any cell that echoes `userdata.get(...)`.
2. Export output-stripped, secret-scrubbed notebooks via `export_sanitized_notebook_ipynb(cells, Path("/content/agy_github_backup_repo/Synaptic_3Way_Matrix_Rebuild.ipynb"))`.
3. Read the GitHub PAT from Colab Secrets (`userdata.get('gtoken')` or `GITHUB_TOKEN`) inside the kernel without printing it.
4. Run `verify_zero_secrets_in_repo(repo_dir, extra_literal_secrets=[gh_token, ...])` — **abort if `leaks_count > 0`**.
5. Push via `push_fleet_to_github_remote(repo_dir, "https://github.com/ItsaFugazi/rebuild.git", gh_token)` (uses clean single-commit history + ephemeral HTTP `AUTHORIZATION` header so tokens never enter `.git/config`).

## 5. Persist Save Checkpoint (`.md` + `.json` + `.dat`)
1. Record metadata (`save_json_metadata`), memory (`save_markdown_memory`), and final checkpoint (`append_dat_log`) via `SynapticPersistenceLedger`.
2. Verify `persistence_ledger.verify_dat_chain()["valid_hash_chain"] == True` and sync updated engine/skills back to `/content/drive/MyDrive/3way matrix/agy_backups/`.
