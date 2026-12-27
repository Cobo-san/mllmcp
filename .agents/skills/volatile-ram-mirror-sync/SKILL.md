---
name: volatile-ram-mirror-sync
description: >-
  Synchronizes and backs up the 3-Way Matrix SQLite WAL database (timeout=30.0) and 10 DuckDB Zstd Parquet tables between /content/3way_matrix_local, /dev/shm/3way_matrix_volatile RAM disk, and Google Drive.
---

# volatile-ram-mirror-sync

Manages the Project Alpha / `agent.md` **Volatile Shared-Memory Database Mirror** (`/dev/shm/3way_matrix_volatile/`) using SQLite's native online backup API (`timeout=30.0`) and Zstd Parquet synchronization for zero-lock, sub-millisecond metadata queries.

## Execution Steps
1. **Hydrate `/dev/shm` Mirror from Persistent Local Matrix**:
   ```bash
   python3 /content/.agents/skills/volatile-ram-mirror-sync/scripts/sync_volatile_mirror.py --direction to-volatile
   ```
2. **Flush Active `/dev/shm` Changes Back to Persistent Local + Google Drive Vault**:
   ```bash
   python3 /content/.agents/skills/volatile-ram-mirror-sync/scripts/sync_volatile_mirror.py --direction to-persistent
   ```
3. **Verification**: Confirm `status == "VOLATILE_CACHE_HOT"`, `sqlite_integrity == "ok"`, and `parquets_mirrored == 10`.
