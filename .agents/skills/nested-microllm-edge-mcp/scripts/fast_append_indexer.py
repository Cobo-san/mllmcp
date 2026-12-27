#!/usr/bin/env python3
"""Cross-System O(1) Append Log & Secondary Index Accelerator (`fast_append_indexer.py`).

Optimizes append latency, byte-offset cursor indexing, and SQLite/DuckDB query throughput across all systems:
  1. Edge Android Termux Nodes (`Moto G Play XT2271DL` 3 GB RAM & `Motorola XT2615-1`)
  2. Chromebook (`Crostini`) Nested FastMCP Router
  3. Cloud VM / Colab Runtime (`/content/3way_matrix_local` + `/dev/shm/3way_matrix_volatile` RAM Mirror)
  4. Google Drive Persistent Vault (`/content/drive/MyDrive/3way matrix`) & GitHub / Codespaces (`mllmcp`)

Capabilities:
  - O(1) tail-seek + sidecar byte-offset index (`synaptic_save_ledger.idx.json`) for `synaptic_save_ledger.dat`
    (eliminates O(N) full-file scans before every `.dat` hash-chained append).
  - O(1) content-addressed `chunk_uid -> {byte_offset, byte_length, sha256}` cursor index
    (`append_ledger.idx.json`) for `raw/append_ledger.jsonl` delta appends.
  - Complete SQLite WAL + secondary B-Tree indexes (`CREATE INDEX IF NOT EXISTS ...`) + `ANALYZE`
    across `chunks`, `forged_entities`, `model_containers`, `agent_containers`, `agent_cluster_containers`,
    `cluster_dispatch_log`, `cross_project_rebuilds`, `healing_events`, `rebuild_runs`, and `append_log_index`
    so `append_and_rebuild` (`GROUP BY rel_path, heading`), category pre-filtering, and port/slug lookups
    run without full-table scans.
  - Fast cross-system append API (`fast_append_event`) that atomically appends to `.dat`, updates the O(1)
    sidecar cursor index, records the indexed row in SQLite (`timeout=30.0`), and optionally syncs `/dev/shm` + Drive.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import time
from typing import Any


DEFAULT_LOCAL_ROOT = Path(os.environ.get("SYNAPTIC_ROOT", "/content"))
DEFAULT_MATRIX_ROOT = Path(os.environ.get("SYNAPTIC_MATRIX_ROOT", "/content/3way_matrix_local"))
DEFAULT_SHM_ROOT = Path(os.environ.get("SYNAPTIC_SHM_ROOT", "/dev/shm/3way_matrix_volatile"))
DEFAULT_DRIVE_ROOT = Path(os.environ.get("SYNAPTIC_DRIVE_ROOT", "/content/drive/MyDrive/3way matrix"))


SQLITE_SECONDARY_INDEX_DDL = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA temp_store=MEMORY;
PRAGMA cache_size=-32768;

CREATE TABLE IF NOT EXISTS append_log_index (
    seq INTEGER PRIMARY KEY,
    timestamp TEXT NOT NULL,
    system_node TEXT NOT NULL,
    event_type TEXT NOT NULL,
    component TEXT NOT NULL,
    byte_offset INTEGER NOT NULL,
    byte_length INTEGER NOT NULL,
    prev_sha256 TEXT NOT NULL,
    record_sha256 TEXT NOT NULL,
    summary TEXT DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_append_log_ts ON append_log_index(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_append_log_component_event ON append_log_index(component, event_type, seq DESC);
CREATE INDEX IF NOT EXISTS idx_append_log_node ON append_log_index(system_node, seq DESC);
CREATE UNIQUE INDEX IF NOT EXISTS idx_append_log_sha256 ON append_log_index(record_sha256);

CREATE INDEX IF NOT EXISTS idx_chunks_relpath_heading_ver ON chunks(rel_path, heading, version DESC);
CREATE INDEX IF NOT EXISTS idx_chunks_sha256 ON chunks(sha256);
CREATE INDEX IF NOT EXISTS idx_chunks_category_health ON chunks(primary_category, health_score DESC);
CREATE INDEX IF NOT EXISTS idx_chunks_platform_ext ON chunks(platform, ext);
CREATE INDEX IF NOT EXISTS idx_chunks_asset_updated ON chunks(asset_id, updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_forged_type_slug ON forged_entities(entity_type, slug);
CREATE INDEX IF NOT EXISTS idx_forged_category_status ON forged_entities(primary_category, status);
CREATE INDEX IF NOT EXISTS idx_forged_sha256 ON forged_entities(sha256);

CREATE INDEX IF NOT EXISTS idx_model_ctr_port_status ON model_containers(port, status);
CREATE INDEX IF NOT EXISTS idx_model_ctr_provider_model ON model_containers(provider, model_id);

CREATE INDEX IF NOT EXISTS idx_agent_ctr_slug_port ON agent_containers(agent_slug, port);
CREATE INDEX IF NOT EXISTS idx_agent_ctr_bound_model ON agent_containers(bound_model, status);

CREATE INDEX IF NOT EXISTS idx_cluster_ctr_topology_status ON agent_cluster_containers(topology, status);
CREATE INDEX IF NOT EXISTS idx_dispatch_cluster_created ON cluster_dispatch_log(cluster_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_rebuilds_type_target ON cross_project_rebuilds(target_type, container_or_cluster_id);
CREATE INDEX IF NOT EXISTS idx_healing_run_chunk ON healing_events(run_id, chunk_uid);
CREATE INDEX IF NOT EXISTS idx_rebuild_runs_space_ts ON rebuild_runs(space_id, timestamp DESC);
"""


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def detect_system_node() -> str:
    if os.environ.get("SYNAPTIC_NODE_ID"):
        return os.environ["SYNAPTIC_NODE_ID"]
    if Path("/data/data/com.termux").exists():
        return os.environ.get("EDGE_NODE_NAME", "termux-android-edge")
    if Path("/dev/.cros_milestone").exists():
        return "chromeos-crostini-router"
    if Path("/content").exists():
        return "colab-synaptic-matrix"
    if os.environ.get("CODESPACES") == "true":
        return "github-codespaces-fleet"
    return "linux-container-node"


def read_tail_last_ndjson(file_path: Path, max_tail_bytes: int = 65536) -> dict[str, Any] | None:
    """O(1) backward seek to parse the final non-comment NDJSON record without scanning the entire file."""
    if not file_path.exists() or file_path.stat().st_size == 0:
        return None
    size = file_path.stat().st_size
    read_len = min(size, max_tail_bytes)
    with file_path.open("rb") as fh:
        fh.seek(size - read_len)
        chunk = fh.read(read_len).decode("utf-8", errors="ignore")
    for line in reversed(chunk.splitlines()):
        raw = line.strip()
        if not raw or raw.startswith("#"):
            continue
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    return None


def build_or_refresh_dat_index(
    dat_path: Path,
    sqlite_path: Path | None = None,
    system_node: str | None = None,
) -> dict[str, Any]:
    """Builds or incrementally catches up `synaptic_save_ledger.idx.json` + SQLite `append_log_index` from byte cursor."""
    node = system_node or detect_system_node()
    idx_path = dat_path.with_suffix(".idx.json")
    dat_path.parent.mkdir(parents=True, exist_ok=True)

    existing_idx: dict[str, Any] = {
        "_schema": "synaptic.dat_append_index.v1",
        "dat_path": str(dat_path),
        "indexed_bytes": 0,
        "latest_seq": 0,
        "latest_sha256": "0" * 64,
        "offsets": {},
    }
    if idx_path.exists():
        try:
            loaded = json.loads(idx_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and int(loaded.get("indexed_bytes", 0)) <= (dat_path.stat().st_size if dat_path.exists() else 0):
                existing_idx = loaded
        except Exception:
            pass

    start_offset = int(existing_idx.get("indexed_bytes", 0))
    offsets: dict[str, dict[str, Any]] = dict(existing_idx.get("offsets", {}))
    latest_seq = int(existing_idx.get("latest_seq", 0))
    latest_sha = str(existing_idx.get("latest_sha256", "0" * 64))
    new_rows: list[tuple[Any, ...]] = []

    if dat_path.exists() and dat_path.stat().st_size > start_offset:
        with dat_path.open("rb") as fh:
            fh.seek(start_offset)
            cursor = start_offset
            while True:
                raw_line = fh.readline()
                if not raw_line:
                    break
                line_len = len(raw_line)
                txt = raw_line.decode("utf-8", errors="ignore").strip()
                if txt and not txt.startswith("#"):
                    try:
                        rec = json.loads(txt)
                        seq = int(rec["seq"])
                        rec_sha = str(rec["record_sha256"])
                        prev_sha = str(rec.get("prev_sha256", "0" * 64))
                        ts = str(rec.get("timestamp", utc_now_iso()))
                        ev = str(rec.get("event_type", "checkpoint"))
                        comp = str(rec.get("component", "matrix"))
                        summ = str(rec.get("summary", ""))
                        rec_node = str((rec.get("metadata") or {}).get("system_node") or node)
                        offsets[str(seq)] = {
                            "offset": cursor,
                            "length": line_len,
                            "sha256": rec_sha,
                            "timestamp": ts,
                            "component": comp,
                            "event_type": ev,
                        }
                        if seq >= latest_seq:
                            latest_seq = seq
                            latest_sha = rec_sha
                        new_rows.append((seq, ts, rec_node, ev, comp, cursor, line_len, prev_sha, rec_sha, summ))
                    except Exception:
                        pass
                cursor += line_len
            start_offset = cursor

    existing_idx.update(
        {
            "_updated_at": utc_now_iso(),
            "system_node": node,
            "indexed_bytes": start_offset,
            "total_indexed_records": len(offsets),
            "latest_seq": latest_seq,
            "latest_sha256": latest_sha,
            "offsets": offsets,
        }
    )
    idx_path.write_text(json.dumps(existing_idx, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if sqlite_path and sqlite_path.exists():
        with sqlite3.connect(sqlite_path, timeout=30.0) as conn:
            conn.executescript(SQLITE_SECONDARY_INDEX_DDL)
            if new_rows:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO append_log_index (
                        seq, timestamp, system_node, event_type, component,
                        byte_offset, byte_length, prev_sha256, record_sha256, summary
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    new_rows,
                )
            conn.commit()

    return {
        "index_path": str(idx_path),
        "indexed_bytes": start_offset,
        "total_indexed_records": len(offsets),
        "newly_indexed_records": len(new_rows),
        "latest_seq": latest_seq,
        "latest_sha256": latest_sha,
    }


def build_or_refresh_raw_ledger_index(raw_ledger_path: Path) -> dict[str, Any]:
    """Incremental byte-offset index (`append_ledger.idx.json`) for `raw/append_ledger.jsonl` (`chunk_uid -> offset`)."""
    idx_path = raw_ledger_path.with_suffix(".idx.json")
    existing: dict[str, Any] = {
        "_schema": "synaptic.raw_append_index.v1",
        "ledger_path": str(raw_ledger_path),
        "indexed_bytes": 0,
        "total_records": 0,
        "chunk_offsets": {},
    }
    if idx_path.exists() and raw_ledger_path.exists():
        try:
            loaded = json.loads(idx_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and int(loaded.get("indexed_bytes", 0)) <= raw_ledger_path.stat().st_size:
                existing = loaded
        except Exception:
            pass

    start_offset = int(existing.get("indexed_bytes", 0))
    chunk_offsets: dict[str, list[int | str]] = dict(existing.get("chunk_offsets", {}))
    added = 0

    if raw_ledger_path.exists() and raw_ledger_path.stat().st_size > start_offset:
        with raw_ledger_path.open("rb") as fh:
            fh.seek(start_offset)
            cursor = start_offset
            while True:
                raw_line = fh.readline()
                if not raw_line:
                    break
                line_len = len(raw_line)
                txt = raw_line.decode("utf-8", errors="ignore").strip()
                if txt:
                    try:
                        obj = json.loads(txt)
                        uid = str(obj.get("chunk_uid") or obj.get("id") or f"offset_{cursor}")
                        sha = str(obj.get("sha256", ""))
                        chunk_offsets[uid] = [cursor, line_len, sha]
                        added += 1
                    except Exception:
                        pass
                cursor += line_len
            start_offset = cursor

    existing.update(
        {
            "_updated_at": utc_now_iso(),
            "indexed_bytes": start_offset,
            "total_records": len(chunk_offsets),
            "chunk_offsets": chunk_offsets,
        }
    )
    if raw_ledger_path.parent.exists():
        idx_path.write_text(json.dumps(existing, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")

    return {
        "raw_index_path": str(idx_path),
        "indexed_bytes": start_offset,
        "total_chunks_indexed": len(chunk_offsets),
        "newly_indexed_chunks": added,
    }


def optimize_sqlite_indexes(sqlite_path: Path) -> dict[str, Any]:
    """Creates all secondary B-Tree indexes, runs ANALYZE, and checkpoints WAL for fast appends & zero-scan lookups."""
    if not sqlite_path.exists():
        return {"optimized": False, "reason": f"missing {sqlite_path}"}
    t0 = time.perf_counter()
    with sqlite3.connect(sqlite_path, timeout=30.0) as conn:
        conn.executescript(SQLITE_SECONDARY_INDEX_DDL)
        conn.execute("ANALYZE;")
        conn.execute("PRAGMA optimize;")
        conn.commit()
        indexes = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_autoindex%' ORDER BY name;"
            ).fetchall()
        ]
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "optimized": True,
        "sqlite_path": str(sqlite_path),
        "custom_btree_index_count": len(indexes),
        "indexes": indexes,
        "elapsed_ms": elapsed_ms,
    }


def fast_append_event(
    event_type: str,
    component: str,
    summary: str,
    artifacts: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
    local_root: Path = DEFAULT_LOCAL_ROOT,
    matrix_root: Path = DEFAULT_MATRIX_ROOT,
    drive_root: Path = DEFAULT_DRIVE_ROOT,
    shm_root: Path = DEFAULT_SHM_ROOT,
) -> dict[str, Any]:
    """O(1) hash-chained `.dat` append using sidecar byte-offset cursor + indexed SQLite row + Drive/SHM mirror."""
    t0 = time.perf_counter()
    node = detect_system_node()
    dat_path = local_root / "logs" / "synaptic_save_ledger.dat"
    idx_path = dat_path.with_suffix(".idx.json")
    sqlite_path = matrix_root / "metadata" / "matrix_metadata.sqlite"
    dat_path.parent.mkdir(parents=True, exist_ok=True)

    # Hydrate from Drive if cold start
    drive_dat = drive_root / "persistence_state" / "logs" / "synaptic_save_ledger.dat"
    if drive_dat.exists() and (not dat_path.exists() or dat_path.stat().st_size < drive_dat.stat().st_size):
        shutil.copy2(drive_dat, dat_path)

    if not dat_path.exists() or dat_path.stat().st_size == 0:
        header = f"# SYNAPTIC_3WAY_MATRIX_SAVE_LEDGER_V1 format=hash_chained_ndjson_dat created_at={utc_now_iso()}\n"
        dat_path.write_text(header, encoding="utf-8")

    # Fast O(1) cursor lookup via sidecar index or 64KB tail seek (zero full-file scan)
    cur_size = dat_path.stat().st_size
    prev_seq = 0
    prev_hash = "0" * 64
    idx_doc: dict[str, Any] | None = None
    if idx_path.exists():
        try:
            cand = json.loads(idx_path.read_text(encoding="utf-8"))
            if int(cand.get("indexed_bytes", -1)) == cur_size:
                idx_doc = cand
                prev_seq = int(cand.get("latest_seq", 0))
                prev_hash = str(cand.get("latest_sha256", "0" * 64))
        except Exception:
            idx_doc = None

    if idx_doc is None:
        tail_rec = read_tail_last_ndjson(dat_path)
        if tail_rec:
            prev_seq = int(tail_rec.get("seq", 0))
            prev_hash = str(tail_rec.get("record_sha256", "0" * 64))
        build_or_refresh_dat_index(dat_path, sqlite_path if sqlite_path.exists() else None, system_node=node)
        idx_doc = json.loads(idx_path.read_text(encoding="utf-8"))
        cur_size = dat_path.stat().st_size

    seq = prev_seq + 1
    ts = utc_now_iso()
    merged_meta = {"system_node": node, "indexed_fast_append": True, **(metadata or {})}
    base_payload = {
        "seq": seq,
        "timestamp": ts,
        "event_type": event_type,
        "component": component,
        "summary": summary,
        "drive_mounted": (Path("/content/drive/MyDrive").exists()),
        "artifacts": artifacts or [],
        "metadata": merged_meta,
        "prev_sha256": prev_hash,
    }
    rec_hash = sha256_text(json.dumps(base_payload, sort_keys=True, ensure_ascii=False))
    record = {**base_payload, "record_sha256": rec_hash}
    raw_bytes = (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8")

    with dat_path.open("ab") as fh:
        offset = fh.tell()
        fh.write(raw_bytes)
        fh.flush()
        os.fsync(fh.fileno())

    # O(1) incremental sidecar index update
    offsets = idx_doc.setdefault("offsets", {})
    offsets[str(seq)] = {
        "offset": offset,
        "length": len(raw_bytes),
        "sha256": rec_hash,
        "timestamp": ts,
        "component": component,
        "event_type": event_type,
    }
    idx_doc.update(
        {
            "_updated_at": ts,
            "system_node": node,
            "indexed_bytes": offset + len(raw_bytes),
            "total_indexed_records": len(offsets),
            "latest_seq": seq,
            "latest_sha256": rec_hash,
        }
    )
    idx_path.write_text(json.dumps(idx_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Update latest_save_manifest.json
    manifest_path = local_root / "metadata" / "latest_save_manifest.json"
    if manifest_path.parent.exists():
        manifest_doc = {
            "latest_seq": seq,
            "latest_timestamp": ts,
            "latest_event_type": event_type,
            "latest_component": component,
            "latest_record_sha256": rec_hash,
            "latest_byte_offset": offset,
            "local_dat_path": str(dat_path),
            "local_idx_path": str(idx_path),
            "drive_synced": False,
            "local_dat_bytes": offset + len(raw_bytes),
        }
        if drive_root.parent.exists():
            drive_dat.parent.mkdir(parents=True, exist_ok=True)
            if not drive_dat.exists() or drive_dat.stat().st_size != offset:
                shutil.copy2(dat_path, drive_dat)
            else:
                with drive_dat.open("ab") as dfh:
                    dfh.write(raw_bytes)
                    dfh.flush()
            shutil.copy2(idx_path, drive_dat.with_suffix(".idx.json"))
            manifest_doc["drive_synced"] = True
            manifest_doc["drive_dat_path"] = str(drive_dat)
            drive_meta_dir = drive_root / "persistence_state" / "metadata"
            drive_meta_dir.mkdir(parents=True, exist_ok=True)
            (drive_meta_dir / "latest_save_manifest.json").write_text(
                json.dumps(manifest_doc, indent=2) + "\n", encoding="utf-8"
            )
        manifest_path.write_text(json.dumps(manifest_doc, indent=2) + "\n", encoding="utf-8")

    # Insert indexed row into SQLite WAL (local + /dev/shm volatile mirror if active)
    for db_target in (sqlite_path, shm_root / "metadata" / "matrix_metadata.sqlite"):
        if db_target.exists():
            with sqlite3.connect(db_target, timeout=30.0) as conn:
                conn.executescript(SQLITE_SECONDARY_INDEX_DDL)
                conn.execute(
                    """
                    INSERT OR REPLACE INTO append_log_index (
                        seq, timestamp, system_node, event_type, component,
                        byte_offset, byte_length, prev_sha256, record_sha256, summary
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (seq, ts, node, event_type, component, offset, len(raw_bytes), prev_hash, rec_hash, summary),
                )
                conn.commit()

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "seq": seq,
        "system_node": node,
        "byte_offset": offset,
        "byte_length": len(raw_bytes),
        "record_sha256": rec_hash,
        "elapsed_ms": elapsed_ms,
    }


def index_all_systems(
    local_root: Path = DEFAULT_LOCAL_ROOT,
    matrix_root: Path = DEFAULT_MATRIX_ROOT,
    shm_root: Path = DEFAULT_SHM_ROOT,
    drive_root: Path = DEFAULT_DRIVE_ROOT,
) -> dict[str, Any]:
    """Indexes SQLite WAL, volatile `/dev/shm` mirror, `.dat` save ledger, and `raw/append_ledger.jsonl`, then mirrors to Drive."""
    sqlite_local = matrix_root / "metadata" / "matrix_metadata.sqlite"
    sqlite_shm = shm_root / "metadata" / "matrix_metadata.sqlite"
    dat_path = local_root / "logs" / "synaptic_save_ledger.dat"
    raw_ledger = matrix_root / "raw" / "append_ledger.jsonl"

    local_db_res = optimize_sqlite_indexes(sqlite_local)
    dat_idx_res = build_or_refresh_dat_index(dat_path, sqlite_local if sqlite_local.exists() else None)
    raw_idx_res = build_or_refresh_raw_ledger_index(raw_ledger)

    # Export append_log_index.parquet for zero-token DuckDB queries across systems
    parquet_exported = False
    if sqlite_local.exists():
        try:
            import pandas as pd

            with sqlite3.connect(sqlite_local, timeout=30.0) as conn:
                df_idx = pd.read_sql_query("SELECT * FROM append_log_index ORDER BY seq ASC", conn)
            pq_path = matrix_root / "metadata" / "append_log_index.parquet"
            df_idx.to_parquet(pq_path, compression="zstd", index=False)
            parquet_exported = True
        except Exception:
            parquet_exported = False

    # Mirror indexed SQLite & Parquets to /dev/shm volatile cache if /dev/shm is available
    shm_res: dict[str, Any] = {"available": Path("/dev/shm").exists(), "synced": False}
    if Path("/dev/shm").exists() and sqlite_local.exists():
        sqlite_shm.parent.mkdir(parents=True, exist_ok=True)
        s_conn = sqlite3.connect(sqlite_local, timeout=30.0)
        d_conn = sqlite3.connect(sqlite_shm, timeout=30.0)
        with d_conn:
            s_conn.backup(d_conn, pages=-1)
        integrity = d_conn.execute("PRAGMA integrity_check;").fetchone()[0]
        s_conn.close()
        d_conn.close()
        for pq in (matrix_root / "metadata").glob("*.parquet"):
            shutil.copy2(pq, sqlite_shm.parent / pq.name)
        shm_res = {"available": True, "synced": True, "sqlite_integrity": integrity}

    # Mirror indexes to Google Drive vault if mounted
    drive_mirrored: list[str] = []
    if drive_root.exists():
        for src, dst in (
            (dat_path.with_suffix(".idx.json"), drive_root / "persistence_state" / "logs" / "synaptic_save_ledger.idx.json"),
            (raw_ledger.with_suffix(".idx.json"), drive_root / "raw" / "append_ledger.idx.json"),
            (sqlite_local, drive_root / "metadata" / "matrix_metadata.sqlite"),
            (matrix_root / "metadata" / "append_log_index.parquet", drive_root / "metadata" / "append_log_index.parquet"),
        ):
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                drive_mirrored.append(str(dst))

    return {
        "system_node": detect_system_node(),
        "sqlite_local_indexes": local_db_res,
        "dat_offset_index": dat_idx_res,
        "raw_chunk_offset_index": raw_idx_res,
        "append_log_parquet_exported": parquet_exported,
        "volatile_shm_mirror": shm_res,
        "drive_mirrored_count": len(drive_mirrored),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Cross-System O(1) Append Log & Secondary Index Accelerator")
    parser.add_argument("--index-all", action="store_true", help="Build/refresh byte-offset & SQLite B-Tree indexes across all planes")
    parser.add_argument("--append", action="store_true", help="Append a hash-chained indexed event in O(1) time")
    parser.add_argument("--event-type", default="cross_system_fast_append")
    parser.add_argument("--component", default="fast_append_indexer")
    parser.add_argument("--summary", default="Indexed cross-system checkpoint")
    parser.add_argument("--lookup-seq", type=int, default=0, help="O(1) byte-offset random read of a .dat record by seq")
    args = parser.parse_args()

    if args.lookup_seq > 0:
        dat_path = DEFAULT_LOCAL_ROOT / "logs" / "synaptic_save_ledger.dat"
        idx_path = dat_path.with_suffix(".idx.json")
        if not idx_path.exists():
            build_or_refresh_dat_index(dat_path)
        idx_doc = json.loads(idx_path.read_text(encoding="utf-8"))
        entry = idx_doc.get("offsets", {}).get(str(args.lookup_seq))
        if not entry:
            raise SystemExit(f"Sequence {args.lookup_seq} not found in {idx_path}")
        with dat_path.open("rb") as fh:
            fh.seek(int(entry["offset"]))
            raw = fh.read(int(entry["length"])).decode("utf-8")
        print(raw.strip())
        return

    if args.append:
        res = fast_append_event(
            event_type=args.event_type,
            component=args.component,
            summary=args.summary,
        )
        print(json.dumps(res, indent=2))
        return

    print(json.dumps(index_all_systems(), indent=2))


if __name__ == "__main__":
    main()
