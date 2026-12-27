#!/usr/bin/env python3
"""Atomic SQLite WAL + 10-Parquet Bidirectional Sync between /content/3way_matrix_local, /dev/shm/3way_matrix_volatile, and Google Drive."""
from __future__ import annotations
import argparse, json, shutil, sqlite3
from pathlib import Path

LOCAL_ROOT = Path("/content/3way_matrix_local")
SHM_ROOT = Path("/dev/shm/3way_matrix_volatile")
DRIVE_ROOT = Path("/content/drive/MyDrive/3way matrix")


def sync_volatile_and_persistent(direction: str = "to-volatile", sync_drive: bool = True) -> dict:
    local_db = LOCAL_ROOT / "metadata" / "matrix_metadata.sqlite"
    shm_meta = SHM_ROOT / "metadata"
    shm_meta.mkdir(parents=True, exist_ok=True)
    shm_db = shm_meta / "matrix_metadata.sqlite"

    if direction == "to-volatile":
        src_db, dst_db = local_db, shm_db
        src_meta, dst_meta = LOCAL_ROOT / "metadata", shm_meta
    else:
        src_db, dst_db = shm_db, local_db
        src_meta, dst_meta = shm_meta, LOCAL_ROOT / "metadata"

    if not src_db.exists():
        raise FileNotFoundError(f"Source SQLite database not found: {src_db}")

    with sqlite3.connect(src_db, timeout=30.0) as s_conn:
        s_conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        s_conn.commit()

    s_conn = sqlite3.connect(src_db, timeout=30.0)
    d_conn = sqlite3.connect(dst_db, timeout=30.0)
    with d_conn:
        s_conn.backup(d_conn, pages=-1)
    integrity = d_conn.execute("PRAGMA integrity_check;").fetchone()[0]
    counts = {
        tbl: d_conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        for tbl in ("agent_containers", "agent_cluster_containers", "model_containers", "cross_project_rebuilds")
    }
    s_conn.close()
    d_conn.close()

    copied_pqs = []
    for pq in sorted(src_meta.glob("*.parquet")):
        shutil.copy2(pq, dst_meta / pq.name)
        copied_pqs.append(pq.name)

    drive_synced = False
    if sync_drive and DRIVE_ROOT.exists():
        drive_meta = DRIVE_ROOT / "metadata"
        drive_meta.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local_db, drive_meta / "matrix_metadata.sqlite")
        for pq in sorted((LOCAL_ROOT / "metadata").glob("*.parquet")):
            shutil.copy2(pq, drive_meta / pq.name)
        drive_synced = True

    return {
        "direction": direction,
        "sqlite_integrity": integrity,
        "entity_counts": counts,
        "parquets_mirrored": len(copied_pqs),
        "drive_synced": drive_synced,
        "status": "VOLATILE_CACHE_HOT" if integrity == "ok" else "DEGRADED",
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--direction", choices=("to-volatile", "to-persistent"), default="to-volatile")
    ap.add_argument("--no-drive", action="store_true")
    args = ap.parse_args()
    print(json.dumps(sync_volatile_and_persistent(args.direction, sync_drive=not args.no_drive), indent=2))
