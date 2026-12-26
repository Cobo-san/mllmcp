---
name: synaptic-automation-commands
description: Runs the Synaptic automation commands (/createknowledge, /createbrain, /createclass, /automation, /createskill, /goal, /learn) against the local 3-Way Matrix via SynapticAutomationEngine, then persists to Drive, GitHub repo, and USB package.
---
# Synaptic Automation Commands

Run any command with:
```bash
python3 /content/.agents/plugins/synaptic-automation-commands/scripts/synaptic_cmd.py "<command>"
```

| Command | Args | Effect |
|---|---|---|
| `/createknowledge` | `Title :: body` | Writes knowledge `.md` (memory + `.agents/knowledge`) |
| `/createbrain` | `[epochs]` (default 18) | Trains 128-D `SynapticSelfHealingNet` → `neural/self_healing_brain.pt` |
| `/createclass` | `[domain]` (default `mcp`) | Generates curriculum/SFT class datasets |
| `/automation` | `task text` | Closed-loop diagnostics + nested MCP verification + vault sync |
| `/createskill` | `name :: description` | Forges a new skill into `.agents/skills` |
| `/goal` | `goal text` | Evaluates goal metrics (routing acc, token savings, spend) |
| `/learn` | `lesson` | Persists a lesson to memory |

## After any write command (persist everywhere)
0. Ensure `/content/nested_microllm_mcp/` scripts are hydrated (`cp -rn /content/agy_github_backup_repo/nested_microllm_mcp/. /content/nested_microllm_mcp/`) and git author is set in `/content/agy_github_backup_repo` (`git config user.name` / `user.email`) so ephemeral Colab commits do not fail with exit `128`.
1. `python3 /content/nested_microllm_mcp/lock_verified_readonly.py --unlock` (before writing, if locked)
2. `python3 /content/nested_microllm_mcp/finalize_notebook_and_checkpoint.py` (Drive + repo + `.dat` ledger)
3. `python3 /content/nested_microllm_mcp/package_usb_portable_vault.py` (USB/PC package; PC: `Sync-ToUSBDrive.ps1`)
4. `bash /content/agy_github_backup_repo/scripts/run_codespaces_smoke_test.sh`
5. `python3 /content/nested_microllm_mcp/lock_verified_readonly.py --lock && ... --verify`

## Volatile RAM Mirror & SQLite/Parquet Parity Guardrails
- Always connect to `matrix_metadata.sqlite` with `timeout=30.0`, checkpoint WAL (`PRAGMA wal_checkpoint(TRUNCATE)`), mirror via SQLite online `backup()` to `/dev/shm/3way_matrix_volatile/metadata/matrix_metadata.sqlite`, and ensure all 10 metadata Parquets (including `agent_containers.parquet` & `cross_project_rebuilds.parquet`) match SQLite row counts (`19` agents, `20` clusters, `22` models, `39` rebuilds).

Never echo secrets; GitHub push only after `verify_zero_secrets_in_repo`, gated on `gtoken`.
