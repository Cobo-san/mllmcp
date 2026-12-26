"""Synaptic Rebuild Persistence, Memory (.md), Metadata (.json), and Append-Only Save Ledger (.dat).

Designed for ephemeral Colab sessions backed by Google Drive (`/content/drive/MyDrive/3way matrix`).
Provides:
1. Labeled Section 0 Drive Mount + Automatic Session Rebuild & SQLite Lock Self-Heal (`mount_and_rebuild_session`).
2. Structured Markdown Memory Vault (`/content/memory/*.md` + `/content/.agents/knowledge/*.md` + Drive mirror).
3. Structured JSON Metadata State (`/content/metadata/*.json` + Drive mirror).
4. Append-Only `.dat` Save Log (`/content/logs/synaptic_save_ledger.dat` + Drive mirror) appended on EVERY save.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional


LOCAL_ROOT = Path("/content")
DRIVE_MOUNT = Path("/content/drive")
DRIVE_MATRIX_ROOT = DRIVE_MOUNT / "MyDrive" / "3way matrix"

LOCAL_MEMORY_DIR = LOCAL_ROOT / "memory"
LOCAL_AGENTS_KNOWLEDGE_DIR = LOCAL_ROOT / ".agents" / "knowledge"
LOCAL_METADATA_DIR = LOCAL_ROOT / "metadata"
LOCAL_LOG_DIR = LOCAL_ROOT / "logs"

LOCAL_DAT_LOG = LOCAL_LOG_DIR / "synaptic_save_ledger.dat"
LOCAL_SESSION_STATE_JSON = LOCAL_METADATA_DIR / "session_rebuild_state.json"
LOCAL_MEMORY_INDEX_JSON = LOCAL_METADATA_DIR / "memory_registry.json"
LOCAL_SAVE_MANIFEST_JSON = LOCAL_METADATA_DIR / "latest_save_manifest.json"


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class SynapticPersistenceLedger:
    """Manages .md memories, .json metadata, and append-only .dat save logs across /content and Google Drive."""

    def __init__(
        self,
        local_root: Path | str = LOCAL_ROOT,
        drive_matrix_root: Path | str = DRIVE_MATRIX_ROOT,
    ) -> None:
        self.local_root = Path(local_root)
        self.drive_matrix_root = Path(drive_matrix_root)

        self.memory_dir = self.local_root / "memory"
        self.agents_knowledge_dir = self.local_root / ".agents" / "knowledge"
        self.metadata_dir = self.local_root / "metadata"
        self.log_dir = self.local_root / "logs"

        self.dat_path = self.log_dir / "synaptic_save_ledger.dat"
        self.session_json_path = self.metadata_dir / "session_rebuild_state.json"
        self.memory_index_json_path = self.metadata_dir / "memory_registry.json"
        self.save_manifest_json_path = self.metadata_dir / "latest_save_manifest.json"

        for d in (self.memory_dir, self.agents_knowledge_dir, self.metadata_dir, self.log_dir):
            d.mkdir(parents=True, exist_ok=True)

    @property
    def drive_available(self) -> bool:
        return (DRIVE_MOUNT / "MyDrive").exists()

    @property
    def drive_state_dir(self) -> Path:
        return self.drive_matrix_root / "persistence_state"

    @property
    def drive_dat_path(self) -> Path:
        return self.drive_state_dir / "logs" / "synaptic_save_ledger.dat"

    def _hydrate_dat_from_drive_if_needed(self) -> None:
        """Ensures local append-only .dat log starts with full historical Drive records before appending."""
        if self.drive_available and self.drive_dat_path.exists():
            if not self.dat_path.exists() or self.dat_path.stat().st_size < self.drive_dat_path.stat().st_size:
                self.dat_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(self.drive_dat_path, self.dat_path)

    def _last_dat_record_info(self) -> tuple[int, str]:
        self._hydrate_dat_from_drive_if_needed()
        if not self.dat_path.exists() or self.dat_path.stat().st_size == 0:
            return 0, "0" * 64
        idx_path = self.dat_path.with_suffix(".idx.json")
        cur_size = self.dat_path.stat().st_size
        if idx_path.exists():
            try:
                idx_doc = json.loads(idx_path.read_text(encoding="utf-8"))
                if int(idx_doc.get("indexed_bytes", -1)) == cur_size and int(idx_doc.get("latest_seq", 0)) > 0:
                    return int(idx_doc["latest_seq"]), str(idx_doc["latest_sha256"])
            except Exception:
                pass
        # Fast O(1) backward 64KB tail seek before falling back to full scan
        read_len = min(cur_size, 65536)
        with self.dat_path.open("rb") as f_tail:
            f_tail.seek(cur_size - read_len)
            tail_txt = f_tail.read(read_len).decode("utf-8", errors="ignore")
        for line in reversed(tail_txt.splitlines()):
            raw = line.strip()
            if not raw or raw.startswith("#"):
                continue
            try:
                rec = json.loads(raw)
                return int(rec.get("seq", 0)), str(rec.get("record_sha256", "0" * 64))
            except json.JSONDecodeError:
                continue
        seq = 0
        last_hash = "0" * 64
        with self.dat_path.open("r", encoding="utf-8") as f:
            for line in f:
                raw = line.strip()
                if not raw or raw.startswith("#"):
                    continue
                try:
                    rec = json.loads(raw)
                    seq = max(seq, int(rec.get("seq", seq)))
                    last_hash = str(rec.get("record_sha256", last_hash))
                except json.JSONDecodeError:
                    continue
        return seq, last_hash

    def append_dat_log(
        self,
        event_type: str,
        component: str,
        summary: str,
        artifacts: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Appends a hash-chained save record to synaptic_save_ledger.dat (local + Drive) and updates JSON manifest."""
        prev_seq, prev_hash = self._last_dat_record_info()
        if not self.dat_path.exists() or self.dat_path.stat().st_size == 0:
            header = (
                "# SYNAPTIC_3WAY_MATRIX_SAVE_LEDGER_V1 format=hash_chained_ndjson_dat "
                f"created_at={utc_now_iso()}\n"
            )
            with self.dat_path.open("a", encoding="utf-8") as f:
                f.write(header)

        seq = prev_seq + 1
        ts = utc_now_iso()
        base_payload = {
            "seq": seq,
            "timestamp": ts,
            "event_type": event_type,
            "component": component,
            "summary": summary,
            "drive_mounted": self.drive_available,
            "artifacts": artifacts or [],
            "metadata": metadata or {},
            "prev_sha256": prev_hash,
        }
        record_hash = sha256_text(json.dumps(base_payload, sort_keys=True, ensure_ascii=False))
        record = {**base_payload, "record_sha256": record_hash}
        serialized_line = json.dumps(record, ensure_ascii=False) + "\n"

        with self.dat_path.open("ab") as f:
            byte_offset = f.tell()
            raw_bytes = serialized_line.encode("utf-8")
            f.write(raw_bytes)
            f.flush()
            os.fsync(f.fileno())

        # O(1) incremental byte-offset sidecar index update (`synaptic_save_ledger.idx.json`)
        idx_path = self.dat_path.with_suffix(".idx.json")
        try:
            idx_doc: Dict[str, Any] = {}
            if idx_path.exists():
                cand = json.loads(idx_path.read_text(encoding="utf-8"))
                if int(cand.get("indexed_bytes", -1)) == byte_offset:
                    idx_doc = cand
            if not idx_doc:
                idx_doc = {
                    "_schema": "synaptic.dat_append_index.v1",
                    "dat_path": str(self.dat_path),
                    "offsets": {},
                }
            idx_doc.setdefault("offsets", {})[str(seq)] = {
                "offset": byte_offset,
                "length": len(raw_bytes),
                "sha256": record_hash,
                "timestamp": ts,
                "component": component,
                "event_type": event_type,
            }
            idx_doc.update(
                {
                    "_updated_at": ts,
                    "indexed_bytes": byte_offset + len(raw_bytes),
                    "total_indexed_records": len(idx_doc["offsets"]),
                    "latest_seq": seq,
                    "latest_sha256": record_hash,
                }
            )
            idx_path.write_text(json.dumps(idx_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except Exception:
            pass

        # Mirror append to Google Drive .dat ledger immediately when Drive is mounted
        drive_synced = False
        if self.drive_available:
            self.drive_dat_path.parent.mkdir(parents=True, exist_ok=True)
            if not self.drive_dat_path.exists() or self.drive_dat_path.stat().st_size < self.dat_path.stat().st_size - len(serialized_line.encode("utf-8")):
                shutil.copy2(self.dat_path, self.drive_dat_path)
            else:
                with self.drive_dat_path.open("a", encoding="utf-8") as df:
                    df.write(serialized_line)
                    df.flush()
            idx_local = self.dat_path.with_suffix(".idx.json")
            if idx_local.exists():
                shutil.copy2(idx_local, self.drive_dat_path.with_suffix(".idx.json"))
            drive_synced = True

        # Update latest_save_manifest.json without recursive .dat trigger
        manifest = {
            "latest_seq": seq,
            "latest_timestamp": ts,
            "latest_event_type": event_type,
            "latest_component": component,
            "latest_record_sha256": record_hash,
            "local_dat_path": str(self.dat_path),
            "drive_dat_path": str(self.drive_dat_path) if drive_synced else None,
            "drive_synced": drive_synced,
            "local_dat_bytes": self.dat_path.stat().st_size,
        }
        self._write_json_raw(self.save_manifest_json_path, manifest)
        return record

    def _write_json_raw(self, path: Path, payload: Dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        path.write_text(text, encoding="utf-8")
        if self.drive_available:
            rel_name = path.name
            drive_target = self.drive_state_dir / "metadata" / rel_name
            drive_target.parent.mkdir(parents=True, exist_ok=True)
            drive_target.write_text(text, encoding="utf-8")

    def save_json_metadata(
        self,
        filename: str,
        payload: Dict[str, Any],
        component: str = "metadata_store",
        summary: Optional[str] = None,
        log_to_dat: bool = True,
    ) -> Path:
        """Writes a structured .json metadata file (local + Drive) and appends an entry to the .dat save log."""
        if not filename.endswith(".json"):
            filename = f"{filename}.json"
        target = self.metadata_dir / filename
        enriched = {
            "_updated_at": utc_now_iso(),
            "_schema": "synaptic.metadata.v1",
            **payload,
        }
        self._write_json_raw(target, enriched)
        if log_to_dat:
            self.append_dat_log(
                event_type="save_json_metadata",
                component=component,
                summary=summary or f"Saved JSON metadata {filename}",
                artifacts=[str(target)],
                metadata={"filename": filename, "sha256": sha256_file(target), "bytes": target.stat().st_size},
            )
        return target

    def save_markdown_memory(
        self,
        slug: str,
        title: str,
        markdown_body: str,
        tags: Optional[List[str]] = None,
        mirror_to_agents_knowledge: bool = True,
        log_to_dat: bool = True,
    ) -> Path:
        """Writes a .md memory file to /content/memory/, mirrors to .agents/knowledge/ & Drive, updates JSON index, and logs to .dat."""
        clean_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", slug.strip().lower()).strip("-")
        filename = f"{clean_slug}.md"
        ts = utc_now_iso()
        tag_list = tags or ["synaptic-matrix", "memory", "rebuild"]
        frontmatter = (
            "---\n"
            f"memory_id: {clean_slug}\n"
            f"title: {json.dumps(title)}\n"
            f"updated_at: {ts}\n"
            f"tags: {json.dumps(tag_list)}\n"
            "---\n\n"
        )
        full_md = frontmatter + f"# {title}\n\n" + markdown_body.strip() + "\n"

        mem_path = self.memory_dir / filename
        mem_path.write_text(full_md, encoding="utf-8")
        written_paths = [str(mem_path)]

        if mirror_to_agents_knowledge:
            ak_path = self.agents_knowledge_dir / filename
            ak_path.parent.mkdir(parents=True, exist_ok=True)
            ak_path.write_text(full_md, encoding="utf-8")
            written_paths.append(str(ak_path))

        if self.drive_available:
            drive_mem_path = self.drive_state_dir / "memory" / filename
            drive_mem_path.parent.mkdir(parents=True, exist_ok=True)
            drive_mem_path.write_text(full_md, encoding="utf-8")
            written_paths.append(str(drive_mem_path))

        # Update memory_registry.json
        registry: Dict[str, Any] = {"memories": {}}
        if self.memory_index_json_path.exists():
            try:
                registry = json.loads(self.memory_index_json_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                registry = {"memories": {}}
        registry.setdefault("memories", {})[clean_slug] = {
            "memory_id": clean_slug,
            "title": title,
            "updated_at": ts,
            "tags": tag_list,
            "local_path": str(mem_path),
            "agents_knowledge_path": str(self.agents_knowledge_dir / filename) if mirror_to_agents_knowledge else None,
            "sha256": sha256_text(full_md),
            "bytes": len(full_md.encode("utf-8")),
        }
        self._write_json_raw(
            self.memory_index_json_path,
            {"_updated_at": ts, "total_memories": len(registry["memories"]), **registry},
        )

        if log_to_dat:
            self.append_dat_log(
                event_type="save_markdown_memory",
                component="memory_vault",
                summary=f"Saved markdown memory '{title}' ({filename})",
                artifacts=written_paths,
                metadata={"memory_id": clean_slug, "tags": tag_list, "sha256": sha256_text(full_md)},
            )
        return mem_path

    def bootstrap_core_memories_and_json(self, extra_state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Seeds/refreshes core .md memory files and .json metadata manifests and logs to the .dat save ledger."""
        arch_md = self.save_markdown_memory(
            slug="architecture-and-3way-matrix-memory",
            title="3-Way Synaptic Matrix Architecture & Token-Minimization Memory",
            tags=["architecture", "3way-matrix", "token-minimization", "duckdb", "sqlite"],
            markdown_body=(
                "## Three-Plane Storage Contract\n"
                "- **Plane 1 — Raw Store**: Append-only `raw/append_ledger.jsonl` + content-addressed blobs + `raw_chunks.parquet`.\n"
                "- **Plane 2 — Vector Store**: Space-isolated L2-normalized embeddings (`local_minilm_l6_v2_384d` / `gemini-embedding-2`) in `embeddings.npy` + `vectors.parquet`.\n"
                "- **Plane 3 — Metadata & Neural Store**: `matrix_metadata.sqlite` (WAL mode + busy timeout) + `chunks_metadata.parquet` + `SynapticSelfHealingNet`.\n\n"
                "## Token-Minimization Rules\n"
                "- Execute metadata pre-filtering via DuckDB / SQLite (`0` LLM prompt tokens).\n"
                "- Deduplicate retrieved chunks with MMR (`max_peer_similarity=0.85`) and compact citation packing (~80% token reduction).\n"
                "- Persist durable state across `.md` memory files, `.json` metadata registries, and the append-only `synaptic_save_ledger.dat`."
            ),
        )

        rebuild_md = self.save_markdown_memory(
            slug="session-rebuild-and-container-fleet-memory",
            title="Session Rebuild Pipeline, Drive Mount & Cross-Project Container Fleet",
            tags=["rebuild", "drive-mount", "containers", "sqlite-wal", "dat-ledger"],
            markdown_body=(
                "## Notebook Rebuild Lifecycle\n"
                "1. **Section 0 (Top of Notebook)**: Mounts `/content/drive`, restores backed-up Python engines & `.agents/` customizations from `/content/drive/MyDrive/3way matrix/agy_backups`, patches nested SQLite write locks with WAL + `timeout=30.0`, and hydrates `.md`, `.json`, and `.dat` ledgers.\n"
                "2. **Sections 4–12**: Runs Curated Drive Vault ETL (557+ assets, 3,413+ chunks), 3-Way Synaptic Matrix training, 10 Abilities + 8 Cloud/Hybrid Model Containers + 5 Agent Clusters, and Page 2 Cross-Project Local Models & Cluster Rebuilder.\n"
                "3. **Final Section (End of Notebook)**: Flushes all active `.md` memories and `.json` metadata snapshots, appends a verified save checkpoint to `synaptic_save_ledger.dat`, and inspects/verifies the hash-chained `.dat` tail."
            ),
        )

        # Also merge / preserve full AGENTS.md guidelines while adding explicit persistence paths
        agents_md_path = self.local_root / "AGENTS.md"
        existing_agents = agents_md_path.read_text(encoding="utf-8") if agents_md_path.exists() else ""
        index_section = (
            "## 4. Markdown Memory (`.md`), JSON Metadata (`.json`) & Append-Only Save Log (`.dat`)\n"
            f"- **Memory Markdown Dir**: `{self.memory_dir}` & `{self.agents_knowledge_dir}`\n"
            f"- **Metadata JSON Dir**: `{self.metadata_dir}`\n"
            f"- **Append-Only Save Log (`.dat`)**: `{self.dat_path}` (hash-chained NDJSON appended on every save)\n"
            f"- **Drive Persistence Mirror**: `{self.drive_state_dir}`\n"
        )
        if "## 1. Gemini API & SDK Rules" in existing_agents:
            base_part = existing_agents.split("## 4. Markdown Memory")[0].rstrip()
            agents_md_path.write_text(base_part + "\n\n" + index_section, encoding="utf-8")
        else:
            agents_md_path.write_text("# Workspace Agent Memory & Persistence Index\n\n" + index_section, encoding="utf-8")

        state_payload = {
            "drive_mounted": self.drive_available,
            "drive_matrix_root": str(self.drive_matrix_root),
            "memory_files": [str(arch_md), str(rebuild_md), str(agents_md_path)],
            "metadata_files": [
                str(self.session_json_path),
                str(self.memory_index_json_path),
                str(self.save_manifest_json_path),
            ],
            "dat_ledger_path": str(self.dat_path),
            **(extra_state or {}),
        }
        self.save_json_metadata(
            filename="session_rebuild_state.json",
            payload=state_payload,
            component="session_rebuilder",
            summary="Updated session_rebuild_state.json after memory & metadata bootstrap",
        )
        return state_payload

    def read_dat_records(self, tail: int = 25) -> List[Dict[str, Any]]:
        self._hydrate_dat_from_drive_if_needed()
        if not self.dat_path.exists():
            return []
        records: List[Dict[str, Any]] = []
        with self.dat_path.open("r", encoding="utf-8") as f:
            for line in f:
                raw = line.strip()
                if not raw or raw.startswith("#"):
                    continue
                try:
                    records.append(json.loads(raw))
                except json.JSONDecodeError:
                    continue
        return records[-tail:] if tail > 0 else records

    def verify_dat_chain(self) -> Dict[str, Any]:
        records = self.read_dat_records(tail=0)
        prev_hash = "0" * 64
        valid = True
        broken_seq: Optional[int] = None
        for rec in records:
            if rec.get("prev_sha256") != prev_hash:
                valid = False
                broken_seq = rec.get("seq")
                break
            check_payload = {k: v for k, v in rec.items() if k != "record_sha256"}
            expected = sha256_text(json.dumps(check_payload, sort_keys=True, ensure_ascii=False))
            if rec.get("record_sha256") != expected:
                valid = False
                broken_seq = rec.get("seq")
                break
            prev_hash = expected
        return {
            "valid_hash_chain": valid,
            "total_records": len(records),
            "broken_at_seq": broken_seq,
            "latest_seq": records[-1]["seq"] if records else 0,
            "latest_sha256": records[-1]["record_sha256"] if records else None,
            "local_dat_path": str(self.dat_path),
            "drive_dat_path": str(self.drive_dat_path) if self.drive_available else None,
        }


def patch_restored_sqlite_locks_and_dat_hooks(local_root: Path = LOCAL_ROOT) -> Dict[str, Any]:
    """Fixes nested SQLite connection locks in synaptic_vault_sync.py / synaptic_ability_forge.py and wires .dat hooks."""
    patched_files: List[str] = []

    for mod_name in ("synaptic_matrix_brain.py", "synaptic_ability_forge.py", "synaptic_vault_sync.py"):
        mod_path = local_root / mod_name
        if not mod_path.exists():
            continue
        src = mod_path.read_text(encoding="utf-8")
        orig = src

        # 1. Ensure all sqlite3.connect calls have timeout=30.0 so brief overlaps never throw OperationalError
        src = re.sub(
            r"sqlite3\.connect\(\s*([^,\)]+)\s*\)",
            r"sqlite3.connect(\1, timeout=30.0)",
            src,
        )

        # 2. Fix nested outer transaction in CrossProjectContainerRebuilder.rebuild_all_cross_project_containers
        if mod_name == "synaptic_vault_sync.py" and "with sqlite3.connect(self.matrix.sqlite_path" in src:
            # Replace outer `with sqlite3.connect(...) as conn:` wrapping create_model_container / create_cluster_container
            pattern = (
                r"with sqlite3\.connect\(self\.matrix\.sqlite_path[^\)]*\) as conn:\n"
                r"(\s+for m in CROSS_PROJECT_LOCAL_MODELS:)"
            )
            if re.search(pattern, src):
                # Re-open short per-row connections or connect after forge calls instead of holding lock across forge calls
                lines = src.splitlines()
                new_lines: List[str] = []
                in_rebuild_with = False
                rebuild_indent = ""
                for line in lines:
                    m = re.match(r"^(\s*)with sqlite3\.connect\(self\.matrix\.sqlite_path[^\)]*\) as conn:\s*$", line)
                    if m and any("CROSS_PROJECT_LOCAL_MODELS" in l for l in lines[max(0, len(new_lines)):len(new_lines)+6]):
                        in_rebuild_with = True
                        rebuild_indent = m.group(1)
                        new_lines.append(f"{rebuild_indent}# Patched: per-statement SQLite WAL connection to prevent nested database lock")
                        continue
                    if in_rebuild_with:
                        if line.strip() == "":
                            new_lines.append(line)
                            continue
                        if line.startswith(rebuild_indent + "    "):
                            dedented = line[4:]
                            if "conn.execute(" in dedented:
                                stmt_indent = re.match(r"^(\s*)", dedented).group(1)
                                new_lines.append(f"{stmt_indent}with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:")
                                # indent following block of conn.execute
                                new_lines.append("    " + dedented)
                                continue
                            # Check if we are inside a multi-line conn.execute
                            if new_lines and (
                                "with sqlite3.connect(self.matrix.sqlite_path, timeout=30.0) as conn:" in new_lines[-2:]
                                or (new_lines[-1].lstrip().startswith(('"', "'", "(", "m[", "c[", "res[", "json.", "utc", ")")))
                            ):
                                # Check paren balance of previous lines since conn.execute(
                                join_tail = "\n".join(new_lines[-15:])
                                last_exec = join_tail.rfind("conn.execute(")
                                if last_exec != -1:
                                    segment = join_tail[last_exec:]
                                    if segment.count("(") > segment.count(")"):
                                        new_lines.append("    " + dedented)
                                        continue
                            if "conn.commit()" in dedented:
                                continue
                            new_lines.append(dedented)
                            continue
                        else:
                            in_rebuild_with = False
                    new_lines.append(line)
                candidate = "\n".join(new_lines) + ("\n" if src.endswith("\n") else "")
                try:
                    compile(candidate, str(mod_path), "exec")
                    src = candidate
                except SyntaxError:
                    # Fallback safe timeout-only if indentation structure differed
                    src = orig
                    src = re.sub(
                        r"sqlite3\.connect\(\s*([^,\)]+)\s*\)",
                        r"sqlite3.connect(\1, timeout=60.0)",
                        src,
                    )

        if src != orig:
            mod_path.write_text(src, encoding="utf-8")
            patched_files.append(str(mod_path))

    return {"patched_files": patched_files}


def mount_and_rebuild_session(auto_mount_drive: bool = True) -> Dict[str, Any]:
    """Top-of-notebook entrypoint: mounts Google Drive, restores Drive backups/bundles, heals SQLite locks, and logs to .dat."""
    drive_mounted = (DRIVE_MOUNT / "MyDrive").exists()
    if auto_mount_drive and not drive_mounted:
        try:
            from google.colab import drive  # type: ignore
            drive.mount(str(DRIVE_MOUNT), force_remount=False)
            drive_mounted = (DRIVE_MOUNT / "MyDrive").exists()
        except Exception as exc:
            drive_mounted = (DRIVE_MOUNT / "MyDrive").exists()
            mount_error = f"{type(exc).__name__}: {exc}"
        else:
            mount_error = None
    else:
        mount_error = None

    restored_items: List[str] = []
    backup_dir = DRIVE_MATRIX_ROOT / "agy_backups"
    restore_script = backup_dir / "restore_colab_session.sh"
    git_bundle = DRIVE_MATRIX_ROOT / "github_repo_bundle" / "agy_customizations.bundle"

    if drive_mounted:
        # 1. Run restore_colab_session.sh if present
        if restore_script.exists():
            proc = subprocess.run(
                ["bash", str(restore_script)],
                cwd=str(LOCAL_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            restored_items.append(f"restore_colab_session.sh(rc={proc.returncode})")

        # 2. Copy any backed-up python modules from agy_backups or 3way matrix root if not yet in /content
        candidate_dirs = [
            backup_dir,
            backup_dir / "workspace",
            backup_dir / "modules",
            backup_dir / "scripts",
            DRIVE_MATRIX_ROOT,
            DRIVE_MATRIX_ROOT / "forge",
        ]
        for cdir in candidate_dirs:
            if not cdir.exists():
                continue
            for py_file in cdir.glob("*.py"):
                dest = LOCAL_ROOT / py_file.name
                if py_file.name != "synaptic_rebuild_persistence.py" and not dest.exists():
                    shutil.copy2(py_file, dest)
                    restored_items.append(str(dest))

        # 3. Restore git bundle if /content/agy_github_backup_repo is missing and check for python modules inside it
        repo_dir = LOCAL_ROOT / "agy_github_backup_repo"
        if git_bundle.exists() and not repo_dir.exists():
            proc = subprocess.run(
                ["git", "clone", str(git_bundle), str(repo_dir)],
                cwd=str(LOCAL_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode == 0 and repo_dir.exists():
                restored_items.append(str(repo_dir))
                for py_file in repo_dir.rglob("*.py"):
                    if py_file.name in {
                        "drive_skills_etl.py",
                        "synaptic_matrix_brain.py",
                        "synaptic_ability_forge.py",
                        "synaptic_vault_sync.py",
                    } and not (LOCAL_ROOT / py_file.name).exists():
                        shutil.copy2(py_file, LOCAL_ROOT / py_file.name)
                        restored_items.append(str(LOCAL_ROOT / py_file.name))

        # 4. Restore persisted .md and .json files from Drive persistence_state if present
        drive_state = DRIVE_MATRIX_ROOT / "persistence_state"
        if drive_state.exists():
            for sub, dest_dir in (
                ("memory", LOCAL_MEMORY_DIR),
                ("metadata", LOCAL_METADATA_DIR),
            ):
                src_sub = drive_state / sub
                if src_sub.exists():
                    dest_dir.mkdir(parents=True, exist_ok=True)
                    for f in src_sub.iterdir():
                        if f.is_file():
                            shutil.copy2(f, dest_dir / f.name)
                            restored_items.append(str(dest_dir / f.name))

    patch_info = patch_restored_sqlite_locks_and_dat_hooks(LOCAL_ROOT)

    ledger = SynapticPersistenceLedger(local_root=LOCAL_ROOT, drive_matrix_root=DRIVE_MATRIX_ROOT)
    state = ledger.bootstrap_core_memories_and_json(
        extra_state={
            "mount_error": mount_error,
            "restored_items": restored_items,
            "patched_sqlite_files": patch_info["patched_files"],
        }
    )

    # Also mirror synaptic_rebuild_persistence.py itself to Drive so future sessions always have it
    self_path = LOCAL_ROOT / "synaptic_rebuild_persistence.py"
    if drive_mounted and self_path.exists():
        drive_mod_copy = ledger.drive_state_dir / "modules" / self_path.name
        drive_mod_copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self_path, drive_mod_copy)

    dat_rec = ledger.append_dat_log(
        event_type="session_mount_and_rebuild",
        component="section_0_bootstrap",
        summary=(
            f"Drive mounted={drive_mounted}; restored {len(restored_items)} artifacts; "
            f"patched {len(patch_info['patched_files'])} SQLite modules."
        ),
        artifacts=restored_items + state["memory_files"] + state["metadata_files"],
        metadata={
            "drive_mounted": drive_mounted,
            "mount_error": mount_error,
            "patched_files": patch_info["patched_files"],
        },
    )

    return {
        "drive_mounted": drive_mounted,
        "mount_error": mount_error,
        "restored_count": len(restored_items),
        "restored_items": restored_items,
        "patched_files": patch_info["patched_files"],
        "dat_seq": dat_rec["seq"],
        "dat_record_sha256": dat_rec["record_sha256"],
        "dat_path": str(ledger.dat_path),
        "memory_dir": str(ledger.memory_dir),
        "metadata_dir": str(ledger.metadata_dir),
    }
