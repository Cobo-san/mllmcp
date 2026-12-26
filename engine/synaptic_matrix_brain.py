"""Persistent 3-Way Semantic Parallel Matrix (Raw + Vectors + Metadata) & Self-Healing PyTorch Neural Network."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import shutil
import sqlite3
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

from drive_skills_etl import ALL_CATEGORIES, DEFAULT_SYSTEM_INSTRUCTION


CATEGORY_TO_IDX = {cat: idx for idx, cat in enumerate(ALL_CATEGORIES)}
NUM_CATEGORIES = len(ALL_CATEGORIES)
META_FEATURE_DIM = 6 + NUM_CATEGORIES  # 15 structural + category prior features


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_metadata_feature_matrix(chunks_df: pd.DataFrame) -> np.ndarray:
    """Build normalized [N, 15] structural + multi-label prior feature matrix aligned with chunks_df."""
    n = len(chunks_df)
    feats = np.zeros((n, META_FEATURE_DIM), dtype=np.float32)
    if n == 0:
        return feats

    feats[:, 0] = np.clip(np.log1p(chunks_df["est_tokens"].to_numpy(dtype=np.float32)) / 8.0, 0.0, 1.0)
    feats[:, 1] = np.clip(chunks_df["code_ratio"].to_numpy(dtype=np.float32), 0.0, 1.0)
    feats[:, 2] = np.clip(chunks_df["heading_depth"].to_numpy(dtype=np.float32) / 6.0, 0.0, 1.0)
    feats[:, 3] = chunks_df["has_frontmatter"].to_numpy(dtype=np.float32)
    feats[:, 4] = chunks_df["json_valid"].to_numpy(dtype=np.float32)
    feats[:, 5] = chunks_df["has_dead_win_path"].to_numpy(dtype=np.float32)

    for row_idx, cats in enumerate(chunks_df["all_categories"]):
        if isinstance(cats, (list, tuple)):
            for c in cats:
                if c in CATEGORY_TO_IDX:
                    feats[row_idx, 6 + CATEGORY_TO_IDX[c]] = 1.0
    return feats


class VectorizationEngine:
    """Space-isolated semantic embedding engine supporting Local MiniLM/SVD & Gemini Embedding 2."""

    def __init__(
        self,
        backend: str = "local_minilm",
        genai_client: Any = None,
        gemini_dim: int = 768,
    ) -> None:
        self.backend = backend
        self.genai_client = genai_client
        self.gemini_dim = gemini_dim
        self._local_model: Any = None
        self.space_id = ""
        self.dim = 384

        if backend == "gemini-embedding-2":
            self.space_id = f"gemini_embedding_2_{gemini_dim}d"
            self.dim = gemini_dim
        else:
            self.space_id = "local_minilm_l6_v2_384d"
            self.dim = 384

    def _load_local_encoder(self) -> Any:
        if self._local_model is not None:
            return self._local_model
        try:
            from sentence_transformers import SentenceTransformer

            device = "cuda" if torch.cuda.is_available() else "cpu"
            self._local_model = SentenceTransformer("all-MiniLM-L6-v2", device=device)
            self.space_id = "local_minilm_l6_v2_384d"
            self.dim = 384
        except Exception:
            self._local_model = "hashing_fallback"
            self.space_id = "local_hashed_semantic_384d"
            self.dim = 384
        return self._local_model

    def encode_documents(self, titles: list[str], texts: list[str]) -> np.ndarray:
        """Encode documents using matched `title: ... | text: ...` retrieval formatting and L2 normalization."""
        formatted = [
            f"title: {t} | text: {txt[:3000]}" for t, txt in zip(titles, texts)
        ]
        if not formatted:
            return np.zeros((0, self.dim), dtype=np.float32)

        if self.backend == "gemini-embedding-2" and self.genai_client is not None:
            from google.genai import types

            vecs: list[list[float]] = []
            # Per gemini-embeddings-rag skill: embed Embeddings 2 chunks individually
            for doc in formatted:
                resp = self.genai_client.models.embed_content(
                    model="gemini-embedding-2",
                    contents=doc,
                    config=types.EmbedContentConfig(output_dimensionality=self.gemini_dim),
                )
                vecs.append(resp.embeddings[0].values)
            mat = np.asarray(vecs, dtype=np.float32)
            norms = np.linalg.norm(mat, axis=1, keepdims=True) + 1e-12
            return mat / norms

        encoder = self._load_local_encoder()
        if encoder != "hashing_fallback":
            mat = encoder.encode(
                formatted,
                batch_size=64,
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,
            ).astype(np.float32)
            return mat

        from sklearn.feature_extraction.text import HashingVectorizer

        hv = HashingVectorizer(
            n_features=self.dim, alternate_sign=True, norm="l2", ngram_range=(1, 2)
        )
        mat = hv.transform(formatted).toarray().astype(np.float32)
        norms = np.linalg.norm(mat, axis=1, keepdims=True) + 1e-12
        return mat / norms

    def encode_query(self, query: str, task: str = "question answering") -> np.ndarray:
        formatted_q = f"task: {task} | query: {query}"
        if self.backend == "gemini-embedding-2" and self.genai_client is not None:
            from google.genai import types

            resp = self.genai_client.models.embed_content(
                model="gemini-embedding-2",
                contents=formatted_q,
                config=types.EmbedContentConfig(output_dimensionality=self.gemini_dim),
            )
            v = np.asarray(resp.embeddings[0].values, dtype=np.float32)
            return v / (np.linalg.norm(v) + 1e-12)

        encoder = self._load_local_encoder()
        if encoder != "hashing_fallback":
            v = encoder.encode(
                [formatted_q],
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )[0].astype(np.float32)
            return v

        from sklearn.feature_extraction.text import HashingVectorizer

        hv = HashingVectorizer(
            n_features=self.dim, alternate_sign=True, norm="l2", ngram_range=(1, 2)
        )
        v = hv.transform([formatted_q]).toarray()[0].astype(np.float32)
        return v / (np.linalg.norm(v) + 1e-12)


class SynapticSelfHealingNet(nn.Module):
    """Multi-head PyTorch neural network over parallel (Vector + Metadata) representations.

    Heads:
      1. Denoising Semantic Reconstruction Head -> flags corrupted / anomalous chunks
      2. Multi-Label Taxonomy Head -> discovers latent cross-domain links & heals mislabeled metadata
      3. Structural Health & Integrity Critic Head -> scores chunk readiness [0..1]
      4. Active Teaching & Curriculum Utility Head -> prioritizes examples for fine-tuning & syllabus generation
    """

    def __init__(
        self,
        vector_dim: int = 384,
        meta_dim: int = META_FEATURE_DIM,
        hidden_dim: int = 256,
        latent_dim: int = 128,
        num_categories: int = NUM_CATEGORIES,
    ) -> None:
        super().__init__()
        self.vector_dim = vector_dim
        self.meta_dim = meta_dim
        in_dim = vector_dim + meta_dim

        self.input_proj = nn.Sequential(
            nn.Linear(in_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
        )
        self.res_block = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Dropout(0.15),
            nn.Linear(hidden_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
        )
        self.latent_proj = nn.Linear(hidden_dim, latent_dim)

        self.recon_head = nn.Sequential(
            nn.Linear(latent_dim, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, vector_dim),
        )
        self.taxonomy_head = nn.Linear(latent_dim, num_categories)
        self.health_head = nn.Sequential(
            nn.Linear(latent_dim + meta_dim, 64),
            nn.GELU(),
            nn.Linear(64, 1),
        )
        self.teaching_head = nn.Sequential(
            nn.Linear(latent_dim + num_categories, 64),
            nn.GELU(),
            nn.Linear(64, 1),
        )

    def forward(
        self, vectors: torch.Tensor, meta_feats: torch.Tensor, noise_std: float = 0.0
    ) -> dict[str, torch.Tensor]:
        v_in = vectors
        if noise_std > 0.0 and self.training:
            v_in = F.normalize(vectors + torch.randn_like(vectors) * noise_std, dim=-1)

        x = torch.cat([v_in, meta_feats], dim=-1)
        h = self.input_proj(x)
        h = F.gelu(h + self.res_block(h))
        z = F.normalize(self.latent_proj(h), dim=-1)

        recon_vec = F.normalize(self.recon_head(z), dim=-1)
        tax_logits = self.taxonomy_head(z)
        health_score = torch.sigmoid(
            self.health_head(torch.cat([z, meta_feats], dim=-1))
        ).squeeze(-1)
        teaching_score = torch.sigmoid(
            self.teaching_head(torch.cat([z, torch.sigmoid(tax_logits)], dim=-1))
        ).squeeze(-1)

        return {
            "latent": z,
            "recon_vec": recon_vec,
            "taxonomy_logits": tax_logits,
            "health_score": health_score,
            "teaching_score": teaching_score,
        }


@dataclass
class MatrixRebuildReport:
    run_id: str
    appended_chunks: int
    existing_chunks: int
    total_chunks: int
    space_id: str
    vector_dim: int
    final_train_loss: float
    healed_tags_count: int
    repair_queue_count: int
    curriculum_examples: int
    chunks_view_df: pd.DataFrame
    healing_queue_df: pd.DataFrame
    teaching_plan_df: pd.DataFrame
    training_history_df: pd.DataFrame
    paths: dict[str, str]


class PersistentSynapticMatrix:
    """Manages append-only persistent 3-way parallel storage (Raw, Vectors, Metadata) + Neural Self-Healing."""

    def __init__(
        self,
        local_root: str | Path = "/content/3way_matrix_local",
        drive_matrix_root: str | Path | None = "/content/drive/MyDrive/3way matrix",
    ) -> None:
        self.local_root = Path(local_root)
        self.drive_root = Path(drive_matrix_root) if drive_matrix_root else None

        for sub in ("raw/blobs", "vectors", "metadata", "io", "neural", "datasets"):
            (self.local_root / sub).mkdir(parents=True, exist_ok=True)

        self.ledger_path = self.local_root / "raw" / "append_ledger.jsonl"
        self.raw_parquet = self.local_root / "raw" / "raw_chunks.parquet"
        self.sqlite_path = self.local_root / "metadata" / "matrix_metadata.sqlite"
        self.meta_parquet = self.local_root / "metadata" / "chunks_metadata.parquet"
        self.checkpoint_path = self.local_root / "neural" / "self_healing_brain.pt"
        self.metrics_path = self.local_root / "neural" / "training_metrics.jsonl"
        self.telemetry_path = self.local_root / "io" / "synaptic_rebuild_telemetry.jsonl"

        self._hydrate_from_drive_if_needed()
        self._init_sqlite()

    def _hydrate_from_drive_if_needed(self) -> None:
        """Pull existing persistent ledger, vectors, parquets, blobs, neural weights, & metadata from Drive on cold runtime start."""
        if not self.drive_root or not self.drive_root.exists():
            return
        pairs = [
            (self.drive_root / "raw" / "append_ledger.jsonl", self.ledger_path),
            (self.drive_root / "raw" / "raw_chunks.parquet", self.raw_parquet),
            (self.drive_root / "metadata" / "matrix_metadata.sqlite", self.sqlite_path),
            (self.drive_root / "metadata" / "chunks_metadata.parquet", self.meta_parquet),
            (self.drive_root / "neural" / "self_healing_brain.pt", self.checkpoint_path),
            (self.drive_root / "neural" / "training_metrics.jsonl", self.metrics_path),
        ]
        for src, dst in pairs:
            if src.exists() and not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        for src_sub_name in ("vectors", "datasets", "metadata"):
            src_sub = self.drive_root / src_sub_name
            dst_sub = self.local_root / src_sub_name
            if src_sub.exists():
                for f in src_sub.rglob("*"):
                    if f.name.endswith(("-wal", "-shm")):
                        continue
                    rel = f.relative_to(src_sub)
                    target_f = dst_sub / rel
                    if f.is_dir():
                        target_f.mkdir(parents=True, exist_ok=True)
                    elif not target_f.exists():
                        target_f.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(f, target_f)
        # Rehydrate content-addressed raw blobs from raw_chunks.parquet if local blobs dir is empty after cold start
        if self.raw_parquet.exists():
            raw_df = pd.read_parquet(self.raw_parquet, columns=["sha256", "raw_text"])
            for sha, txt in zip(raw_df["sha256"], raw_df["raw_text"]):
                bp = self.local_root / "raw" / "blobs" / sha[:2] / f"{sha}.txt"
                if not bp.exists():
                    bp.parent.mkdir(parents=True, exist_ok=True)
                    bp.write_text(txt, encoding="utf-8")

    def _init_sqlite(self) -> None:
        with sqlite3.connect(self.sqlite_path, timeout=30.0) as conn:
            conn.executescript(
                """
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_uid TEXT PRIMARY KEY,
                    asset_id TEXT,
                    version INTEGER DEFAULT 1,
                    title TEXT,
                    heading TEXT,
                    rel_path TEXT,
                    ext TEXT,
                    platform TEXT,
                    primary_category TEXT,
                    all_categories_json TEXT,
                    healed_categories_json TEXT,
                    user_prompt TEXT,
                    assistant_reply TEXT,
                    char_count INTEGER,
                    est_tokens INTEGER,
                    code_ratio REAL,
                    heading_depth INTEGER,
                    has_frontmatter INTEGER,
                    json_valid INTEGER,
                    has_dead_win_path INTEGER,
                    health_score REAL DEFAULT 1.0,
                    recon_error REAL DEFAULT 0.0,
                    teaching_priority REAL DEFAULT 0.5,
                    healing_prescription TEXT DEFAULT '',
                    reward_ema REAL DEFAULT 0.5,
                    sha256 TEXT,
                    created_at TEXT,
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS healing_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT,
                    chunk_uid TEXT,
                    rel_path TEXT,
                    issue_type TEXT,
                    action_taken TEXT,
                    confidence REAL,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS rebuild_runs (
                    run_id TEXT PRIMARY KEY,
                    timestamp TEXT,
                    appended_chunks INTEGER,
                    total_chunks INTEGER,
                    space_id TEXT,
                    train_loss REAL,
                    healed_count INTEGER
                );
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
                CREATE INDEX IF NOT EXISTS idx_chunks_relpath_heading_ver ON chunks(rel_path, heading, version DESC);
                CREATE INDEX IF NOT EXISTS idx_chunks_sha256 ON chunks(sha256);
                CREATE INDEX IF NOT EXISTS idx_chunks_category_health ON chunks(primary_category, health_score DESC);
                CREATE INDEX IF NOT EXISTS idx_chunks_platform_ext ON chunks(platform, ext);
                CREATE INDEX IF NOT EXISTS idx_chunks_asset_updated ON chunks(asset_id, updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_healing_run_chunk ON healing_events(run_id, chunk_uid);
                CREATE INDEX IF NOT EXISTS idx_rebuild_runs_space_ts ON rebuild_runs(space_id, timestamp DESC);
                CREATE INDEX IF NOT EXISTS idx_append_log_ts ON append_log_index(timestamp DESC);
                CREATE INDEX IF NOT EXISTS idx_append_log_component_event ON append_log_index(component, event_type, seq DESC);
                """
            )

    def sync_to_drive(self) -> dict[str, str]:
        """Persist parallel Raw, Vectors, Metadata, IO, Neural weights, & Datasets to Google Drive `3way matrix`."""
        synced: dict[str, str] = {}
        if not self.drive_root or not self.drive_root.parent.exists():
            return synced

        for sub in ("raw", "vectors", "metadata", "io", "neural", "datasets"):
            (self.drive_root / sub).mkdir(parents=True, exist_ok=True)

        file_targets = [
            "raw/append_ledger.jsonl",
            "raw/raw_chunks.parquet",
            "metadata/matrix_metadata.sqlite",
            "metadata/chunks_metadata.parquet",
            "io/synaptic_rebuild_telemetry.jsonl",
            "neural/self_healing_brain.pt",
            "neural/training_metrics.jsonl",
            "datasets/curriculum_gemini_sft_train.jsonl",
            "datasets/curriculum_messages_sft_train.jsonl",
            "datasets/self_teaching_syllabus.jsonl",
        ]
        for rel in file_targets:
            src = self.local_root / rel
            if src.exists():
                dst = self.drive_root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                synced[rel] = str(dst)

        # Copy active vector store space directories
        for space_dir in (self.local_root / "vectors").iterdir():
            if space_dir.is_dir():
                dst_space = self.drive_root / "vectors" / space_dir.name
                shutil.copytree(space_dir, dst_space, dirs_exist_ok=True)
                synced[f"vectors/{space_dir.name}"] = str(dst_space)

        # Append non-destructive heartbeat into existing 3way matrix/io/synaptic_io.stream if present
        stream_file = self.drive_root / "io" / "synaptic_io.stream"
        if stream_file.exists():
            heartbeat = (
                f"\n[TIMESTAMP: {_utc_now()}]\n"
                f"[VECTOR_TRACK: SYNAPTIC_PARALLEL_REBUILD]\n"
                f"[IDENTITY: COLAB_SELF_HEALING_BRAIN_NET]\n"
                f"[STATUS: SYNCED]\n"
                f"[MATRIX_TARGET: {self.drive_root}]\n"
                f"------------------------------------------------------------------------------\n"
            )
            with stream_file.open("a", encoding="utf-8") as fh:
                fh.write(heartbeat)
            synced["io/synaptic_io.stream"] = str(stream_file)

        return synced

    def append_and_rebuild(
        self,
        chunks_df: pd.DataFrame,
        vectorizer: VectorizationEngine,
        epochs: int = 35,
        lr: float = 2e-3,
        sync_drive: bool = True,
    ) -> MatrixRebuildReport:
        """Append new chunks idempotently, vectorize in parallel, train self-healing net, & export curriculum."""
        now = _utc_now()
        run_id = f"rebuild_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"

        with sqlite3.connect(self.sqlite_path, timeout=30.0) as conn:
            existing_uids = {
                row[0] for row in conn.execute("SELECT chunk_uid FROM chunks").fetchall()
            }
            path_versions = dict(
                conn.execute(
                    "SELECT rel_path || '::' || heading, MAX(version) FROM chunks GROUP BY 1"
                ).fetchall()
            )

            appended = 0
            if not chunks_df.empty:
                with self.ledger_path.open("a", encoding="utf-8") as ledger_fh:
                    for row in chunks_df.to_dict(orient="records"):
                        uid = row["chunk_uid"]
                        if uid in existing_uids:
                            continue

                        key = f"{row['rel_path']}::{row['heading']}"
                        next_ver = int(path_versions.get(key, 0)) + 1
                        path_versions[key] = next_ver
                        op = "APPEND" if next_ver == 1 else "VERSION_UPDATE"

                        # Plane 1: Content-addressed Raw Blob + Append Ledger
                        sha = row["sha256"]
                        blob_path = self.local_root / "raw" / "blobs" / sha[:2] / f"{sha}.txt"
                        blob_path.parent.mkdir(parents=True, exist_ok=True)
                        if not blob_path.exists():
                            blob_path.write_text(row["raw_text"], encoding="utf-8")

                        ledger_event = {
                            "run_id": run_id,
                            "timestamp": now,
                            "op": op,
                            "chunk_uid": uid,
                            "asset_id": row["asset_id"],
                            "version": next_ver,
                            "rel_path": row["rel_path"],
                            "heading": row["heading"],
                            "sha256": sha,
                            "raw_text": row["raw_text"],
                        }
                        ledger_fh.write(json.dumps(ledger_event, ensure_ascii=False) + "\n")

                        # Plane 3: Parallel Metadata row
                        cats_json = json.dumps(row["all_categories"])
                        conn.execute(
                            """
                            INSERT INTO chunks (
                                chunk_uid, asset_id, version, title, heading, rel_path, ext,
                                platform, primary_category, all_categories_json, healed_categories_json,
                                user_prompt, assistant_reply, char_count, est_tokens, code_ratio,
                                heading_depth, has_frontmatter, json_valid, has_dead_win_path,
                                sha256, created_at, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                uid,
                                row["asset_id"],
                                next_ver,
                                row["title"],
                                row["heading"],
                                row["rel_path"],
                                row["ext"],
                                row["platform"],
                                row["primary_category"],
                                cats_json,
                                cats_json,
                                row["user_prompt"],
                                row["assistant_reply"],
                                int(row["char_count"]),
                                int(row["est_tokens"]),
                                float(row["code_ratio"]),
                                int(row["heading_depth"]),
                                int(row["has_frontmatter"]),
                                int(row["json_valid"]),
                                int(row["has_dead_win_path"]),
                                sha,
                                now,
                                now,
                            ),
                        )
                        existing_uids.add(uid)
                        appended += 1
            conn.commit()

            # Load complete unified state from SQLite to rebuild parallel Parquet + Vectors + Neural Net
            all_df = pd.read_sql_query(
                "SELECT * FROM chunks ORDER BY created_at ASC, chunk_uid ASC", conn
            )

        raw_fallback_map: dict[str, str] = {}
        if self.raw_parquet.exists():
            for s_key, r_txt in pd.read_parquet(self.raw_parquet, columns=["sha256", "raw_text"]).itertuples(index=False):
                raw_fallback_map[s_key] = r_txt

        def _load_or_restore_blob(sha_val: str, reply_fallback: str) -> str:
            bp = self.local_root / "raw" / "blobs" / sha_val[:2] / f"{sha_val}.txt"
            if bp.exists():
                return bp.read_text(encoding="utf-8")
            recovered = raw_fallback_map.get(sha_val, reply_fallback or "")
            bp.parent.mkdir(parents=True, exist_ok=True)
            bp.write_text(recovered, encoding="utf-8")
            return recovered

        all_df["all_categories"] = all_df["all_categories_json"].apply(json.loads)
        all_df["raw_text"] = [
            _load_or_restore_blob(s, r)
            for s, r in zip(all_df["sha256"], all_df["assistant_reply"])
        ]

        # Write Plane 1 Raw Parquet
        raw_table_df = all_df[["chunk_uid", "asset_id", "version", "rel_path", "heading", "sha256", "raw_text"]]
        raw_table_df.to_parquet(self.raw_parquet, index=False)

        # Plane 2: Incremental Space-Isolated Vectorization
        # Initialize encoder first so space_id reflects the exact active model
        _ = vectorizer.encode_query("warmup check")
        space_dir = self.local_root / "vectors" / vectorizer.space_id
        space_dir.mkdir(parents=True, exist_ok=True)
        emb_npy = space_dir / "embeddings.npy"
        uids_json = space_dir / "chunk_uids.json"
        manifest_json = space_dir / "manifest.json"
        vec_parquet = space_dir / "vectors.parquet"

        cached_map: dict[str, np.ndarray] = {}
        if emb_npy.exists() and uids_json.exists():
            prev_uids = json.loads(uids_json.read_text(encoding="utf-8"))
            prev_mat = np.load(emb_npy)
            if len(prev_uids) == len(prev_mat) and prev_mat.shape[1] == vectorizer.dim:
                cached_map = {u: prev_mat[i] for i, u in enumerate(prev_uids)}

        missing_mask = [u not in cached_map for u in all_df["chunk_uid"]]
        if any(missing_mask):
            sub_df = all_df.loc[missing_mask]
            new_vecs = vectorizer.encode_documents(
                sub_df["title"].tolist(), sub_df["raw_text"].tolist()
            )
            for u, v in zip(sub_df["chunk_uid"].tolist(), new_vecs):
                cached_map[u] = v

        ordered_uids = all_df["chunk_uid"].tolist()
        if ordered_uids:
            vector_matrix = np.vstack([cached_map[u] for u in ordered_uids]).astype(np.float32)
        else:
            vector_matrix = np.zeros((0, vectorizer.dim), dtype=np.float32)

        np.save(emb_npy, vector_matrix)
        uids_json.write_text(json.dumps(ordered_uids, indent=2), encoding="utf-8")
        manifest_json.write_text(
            json.dumps(
                {
                    "space_id": vectorizer.space_id,
                    "backend": vectorizer.backend,
                    "dimensionality": vectorizer.dim,
                    "normalized": True,
                    "vector_count": len(ordered_uids),
                    "updated_at": now,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        pd.DataFrame(
            {
                "chunk_uid": ordered_uids,
                "space_id": vectorizer.space_id,
                "vector_norm": np.linalg.norm(vector_matrix, axis=1).tolist()
                if len(ordered_uids)
                else [],
                "embedding": [row.tolist() for row in vector_matrix],
            }
        ).to_parquet(vec_parquet, index=False)

        # Train / Warm-Start Self-Healing & Teaching Neural Network
        history_rows, healed_count, healing_df, teaching_df, updated_df = (
            self._train_and_heal(
                run_id=run_id,
                all_df=all_df,
                vector_matrix=vector_matrix,
                epochs=epochs,
                lr=lr,
                now=now,
            )
        )

        # Save Plane 3 Metadata Parquet (without heavy raw_text column for fast parallel analytical joins)
        meta_cols = [c for c in updated_df.columns if c not in ("raw_text", "all_categories")]
        updated_df[meta_cols].to_parquet(self.meta_parquet, index=False)

        # Export Curriculum-Ordered Fine-Tuning JSONL + Self-Teaching Syllabus
        curr_count = self._export_curriculum_datasets(updated_df, teaching_df)

        final_loss = float(history_rows[-1]["total_loss"]) if history_rows else 0.0
        with sqlite3.connect(self.sqlite_path, timeout=30.0) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO rebuild_runs VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    run_id,
                    now,
                    appended,
                    len(updated_df),
                    vectorizer.space_id,
                    final_loss,
                    healed_count,
                ),
            )
            conn.commit()

        with self.telemetry_path.open("a", encoding="utf-8") as tfh:
            tfh.write(
                json.dumps(
                    {
                        "run_id": run_id,
                        "timestamp": now,
                        "appended": appended,
                        "total_chunks": len(updated_df),
                        "space_id": vectorizer.space_id,
                        "final_loss": round(final_loss, 5),
                        "healed_tags": healed_count,
                        "repair_queue": len(healing_df),
                    }
                )
                + "\n"
            )

        synced_paths: dict[str, str] = {}
        if sync_drive:
            synced_paths = self.sync_to_drive()

        return MatrixRebuildReport(
            run_id=run_id,
            appended_chunks=appended,
            existing_chunks=len(updated_df) - appended,
            total_chunks=len(updated_df),
            space_id=vectorizer.space_id,
            vector_dim=vectorizer.dim,
            final_train_loss=final_loss,
            healed_tags_count=healed_count,
            repair_queue_count=len(healing_df),
            curriculum_examples=curr_count,
            chunks_view_df=updated_df,
            healing_queue_df=healing_df,
            teaching_plan_df=teaching_df,
            training_history_df=pd.DataFrame(history_rows),
            paths={
                "local_root": str(self.local_root),
                "drive_root": str(self.drive_root) if self.drive_root else "",
                "raw_parquet": str(self.raw_parquet),
                "vectors_npy": str(emb_npy),
                "meta_sqlite": str(self.sqlite_path),
                "meta_parquet": str(self.meta_parquet),
                "neural_checkpoint": str(self.checkpoint_path),
                "curriculum_gemini_sft": str(
                    self.local_root / "datasets" / "curriculum_gemini_sft_train.jsonl"
                ),
                "synced_drive_files": f"{len(synced_paths)} targets synced",
            },
        )

    def _train_and_heal(
        self,
        run_id: str,
        all_df: pd.DataFrame,
        vector_matrix: np.ndarray,
        epochs: int,
        lr: float,
        now: str,
    ) -> tuple[list[dict[str, float]], int, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        if all_df.empty or len(vector_matrix) == 0:
            return [], 0, pd.DataFrame(), pd.DataFrame(), all_df

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        meta_feats = build_metadata_feature_matrix(all_df)
        vec_dim = vector_matrix.shape[1]

        model = SynapticSelfHealingNet(
            vector_dim=vec_dim, meta_dim=META_FEATURE_DIM
        ).to(device)

        # Warm-start from prior persistent checkpoint if dimensions match
        if self.checkpoint_path.exists():
            try:
                ckpt = torch.load(self.checkpoint_path, map_location=device, weights_only=True)
                if ckpt.get("vector_dim") == vec_dim:
                    model.load_state_dict(ckpt["state_dict"], strict=True)
            except Exception:
                pass

        v_t = torch.from_numpy(vector_matrix).to(device)
        m_t = torch.from_numpy(meta_feats).to(device)
        y_tax = m_t[:, 6:].clone()  # [N, 9] multi-label targets
        # Smooth labels slightly so neural net can discover missing cross-domain links
        y_tax_smooth = y_tax * 0.92 + 0.04

        # Heuristic ground-truth structural integrity target for self-supervision:
        # Penalizes invalid JSON, dead hardcoded Windows paths, tiny fragments, and rewards frontmatter/structure
        token_ok = np.clip(all_df["est_tokens"].to_numpy(dtype=np.float32) / 120.0, 0.2, 1.0)
        json_ok = all_df["json_valid"].to_numpy(dtype=np.float32)
        win_pen = 1.0 - 0.25 * all_df["has_dead_win_path"].to_numpy(dtype=np.float32)
        reward_prior = all_df["reward_ema"].to_numpy(dtype=np.float32)
        y_health_np = np.clip(0.45 * token_ok + 0.35 * json_ok * win_pen + 0.20 * reward_prior, 0.05, 1.0)
        y_health = torch.from_numpy(y_health_np.astype(np.float32)).to(device)

        optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, epochs))

        history: list[dict[str, float]] = []
        batch_size = min(128, len(all_df))
        model.train()

        for epoch in range(1, epochs + 1):
            perm = torch.randperm(len(all_df), device=device)
            ep_recon, ep_tax, ep_health, ep_teach, ep_total = 0.0, 0.0, 0.0, 0.0, 0.0
            steps = 0

            for start in range(0, len(all_df), batch_size):
                idx = perm[start : start + batch_size]
                vb, mb, ytb, yhb = v_t[idx], m_t[idx], y_tax_smooth[idx], y_health[idx]

                out = model(vb, mb, noise_std=0.08)

                # 1. Denoising Cosine + MSE Reconstruction Loss
                cos_loss = (1.0 - (out["recon_vec"] * vb).sum(dim=-1)).mean()
                mse_loss = F.mse_loss(out["recon_vec"], vb)
                loss_recon = cos_loss + 0.5 * mse_loss

                # 2. Multi-Label Taxonomy Classification Loss
                loss_tax = F.binary_cross_entropy_with_logits(out["taxonomy_logits"], ytb)

                # 3. Structural Health Critic Loss
                loss_health = F.mse_loss(out["health_score"], yhb)

                # 4. Self-Supervised Teaching Utility Target:
                # High teaching value when epistemic uncertainty (taxonomy entropy) + novelty is high AND chunk is healthy
                with torch.no_grad():
                    probs = torch.sigmoid(out["taxonomy_logits"])
                    entropy = -(
                        probs * torch.log(probs + 1e-7)
                        + (1.0 - probs) * torch.log(1.0 - probs + 1e-7)
                    ).mean(dim=-1) / math.log(2.0)
                    sim_mat = out["latent"] @ out["latent"].T
                    novelty = 1.0 - sim_mat.mean(dim=-1).clamp(0.0, 1.0)
                    teach_target = torch.clamp(
                        0.45 * entropy + 0.35 * novelty + 0.20 * yhb, 0.0, 1.0
                    )
                loss_teach = F.mse_loss(out["teaching_score"], teach_target)

                loss = 1.2 * loss_recon + 1.0 * loss_tax + 0.8 * loss_health + 0.8 * loss_teach

                optimizer.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()

                ep_recon += float(loss_recon.item())
                ep_tax += float(loss_tax.item())
                ep_health += float(loss_health.item())
                ep_teach += float(loss_teach.item())
                ep_total += float(loss.item())
                steps += 1

            scheduler.step()
            history.append(
                {
                    "epoch": epoch,
                    "total_loss": round(ep_total / max(1, steps), 5),
                    "recon_loss": round(ep_recon / max(1, steps), 5),
                    "taxonomy_loss": round(ep_tax / max(1, steps), 5),
                    "health_loss": round(ep_health / max(1, steps), 5),
                    "teaching_loss": round(ep_teach / max(1, steps), 5),
                }
            )

        torch.save(
            {
                "vector_dim": vec_dim,
                "meta_dim": META_FEATURE_DIM,
                "state_dict": model.state_dict(),
                "updated_at": now,
                "run_id": run_id,
            },
            self.checkpoint_path,
        )
        with self.metrics_path.open("a", encoding="utf-8") as mfh:
            mfh.write(
                json.dumps({"run_id": run_id, "timestamp": now, "final": history[-1]}) + "\n"
            )

        # Inference pass for Self-Healing Diagnostics & Teaching Curriculum
        model.eval()
        with torch.no_grad():
            out_all = model(v_t, m_t, noise_std=0.0)
            recon_err = (1.0 - (out_all["recon_vec"] * v_t).sum(dim=-1)).cpu().numpy()
            tax_probs = torch.sigmoid(out_all["taxonomy_logits"]).cpu().numpy()
            health_scores = out_all["health_score"].cpu().numpy()
            teach_scores = out_all["teaching_score"].cpu().numpy()
            latents = out_all["latent"].cpu().numpy()

        # Near-duplicate / semantic redundancy detection in latent space
        sim_matrix = latents @ latents.T
        np.fill_diagonal(sim_matrix, -1.0)
        max_peer_sim = sim_matrix.max(axis=1)
        nearest_peer_idx = sim_matrix.argmax(axis=1)

        recon_p90 = float(np.percentile(recon_err, 90)) if len(recon_err) >= 10 else 0.5
        healed_count = 0
        healing_rows: list[dict[str, Any]] = []
        healed_cats_col: list[str] = []
        prescriptions_col: list[str] = []

        with sqlite3.connect(self.sqlite_path, timeout=30.0) as conn:
            for i, row in enumerate(all_df.to_dict(orient="records")):
                current_cats = list(row["all_categories"])
                probs_i = tax_probs[i]
                # Neural Cross-Tag Self-Healing: add high-confidence latent categories missed by keyword rules
                discovered = [
                    ALL_CATEGORIES[c_idx]
                    for c_idx, p in enumerate(probs_i)
                    if p >= 0.72 and ALL_CATEGORIES[c_idx] not in current_cats
                ]
                merged_cats = sorted(set(current_cats + discovered))
                healed_json = json.dumps(merged_cats)
                healed_cats_col.append(healed_json)

                issues: list[str] = []
                actions: list[str] = []

                if discovered:
                    healed_count += len(discovered)
                    act = f"Auto-healed latent category links: +{discovered}"
                    conn.execute(
                        """
                        INSERT INTO healing_events (run_id, chunk_uid, rel_path, issue_type, action_taken, confidence, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            run_id,
                            row["chunk_uid"],
                            row["rel_path"],
                            "latent_taxonomy_enrichment",
                            act,
                            float(probs_i.max()),
                            now,
                        ),
                    )

                if int(row["json_valid"]) == 0:
                    issues.append("malformed_json")
                    actions.append("Repair invalid JSON syntax before MCP/tool loading")
                if int(row["has_dead_win_path"]) == 1:
                    issues.append("hardcoded_windows_path")
                    actions.append(
                        "Parameterize C:\\Users\\... path to portable workspace/env root"
                    )
                if float(recon_err[i]) > max(0.35, recon_p90):
                    issues.append("high_semantic_anomaly")
                    actions.append(
                        "Review outlier chunk for truncation or mixed topic boundaries"
                    )
                if float(max_peer_sim[i]) >= 0.965:
                    peer_path = all_df.iloc[int(nearest_peer_idx[i])]["rel_path"]
                    if peer_path != row["rel_path"]:
                        issues.append("semantic_near_duplicate")
                        actions.append(f"Consolidate near-duplicate with `{peer_path}`")

                prescription = "; ".join(actions)
                prescriptions_col.append(prescription)

                if issues:
                    healing_rows.append(
                        {
                            "chunk_uid": row["chunk_uid"],
                            "rel_path": row["rel_path"],
                            "heading": row["heading"],
                            "primary_category": row["primary_category"],
                            "health_score": round(float(health_scores[i]), 4),
                            "recon_error": round(float(recon_err[i]), 4),
                            "issues": ", ".join(issues),
                            "prescription": prescription,
                        }
                    )

                conn.execute(
                    """
                    UPDATE chunks
                    SET healed_categories_json = ?,
                        health_score = ?,
                        recon_error = ?,
                        teaching_priority = ?,
                        healing_prescription = ?,
                        updated_at = ?
                    WHERE chunk_uid = ?
                    """,
                    (
                        healed_json,
                        float(health_scores[i]),
                        float(recon_err[i]),
                        float(teach_scores[i]),
                        prescription,
                        now,
                        row["chunk_uid"],
                    ),
                )
            conn.commit()

        updated_df = all_df.copy()
        updated_df["healed_categories_json"] = healed_cats_col
        updated_df["health_score"] = np.round(health_scores, 4)
        updated_df["recon_error"] = np.round(recon_err, 4)
        updated_df["teaching_priority"] = np.round(teach_scores, 4)
        updated_df["healing_prescription"] = prescriptions_col

        healing_df = pd.DataFrame(healing_rows)
        if not healing_df.empty:
            healing_df = healing_df.sort_values(
                by=["health_score", "recon_error"], ascending=[True, False]
            ).reset_index(drop=True)

        # Build Self-Teaching & Capability Development Syllabus across all 9 categories
        syllabus_rows: list[dict[str, Any]] = []
        cat_counts = updated_df["primary_category"].value_counts().to_dict()
        median_count = max(1, int(np.median(list(cat_counts.values())) if cat_counts else 1))

        for cat in ALL_CATEGORIES:
            sub = updated_df[updated_df["primary_category"] == cat]
            cnt = len(sub)
            avg_health = float(sub["health_score"].mean()) if cnt else 0.0
            avg_teach = float(sub["teaching_priority"].mean()) if cnt else 1.0
            coverage_gap = round(max(0.0, 1.0 - (cnt / (median_count * 1.5))), 3)

            if cnt == 0:
                drill = (
                    f"Bootstrap `{cat}` domain: synthesize 5 canonical Gemini + Antigravity "
                    f"`{cat}` reference examples and append to 3way matrix."
                )
                exemplar = "(none yet)"
            else:
                top_row = sub.sort_values("teaching_priority", ascending=False).iloc[0]
                exemplar = f"{top_row['rel_path']} :: {top_row['heading']}"
                drill = (
                    f"Expand `{cat}` using anchor `{top_row['title']}` — generate multi-turn "
                    f"self-play verification & cross-link with MCP/agents."
                )

            syllabus_rows.append(
                {
                    "category": cat,
                    "chunk_count": cnt,
                    "avg_health": round(avg_health, 4),
                    "avg_teaching_utility": round(avg_teach, 4),
                    "coverage_gap_score": coverage_gap,
                    "top_anchor_chunk": exemplar,
                    "development_action": drill,
                }
            )

        teaching_df = pd.DataFrame(syllabus_rows).sort_values(
            by=["coverage_gap_score", "avg_teaching_utility"], ascending=[False, False]
        ).reset_index(drop=True)

        return history, healed_count, healing_df, teaching_df, updated_df

    def _export_curriculum_datasets(
        self, updated_df: pd.DataFrame, teaching_df: pd.DataFrame
    ) -> int:
        """Export healthy, neural-ranked curriculum fine-tuning JSONL + self-teaching syllabus."""
        ds_dir = self.local_root / "datasets"
        gem_path = ds_dir / "curriculum_gemini_sft_train.jsonl"
        msg_path = ds_dir / "curriculum_messages_sft_train.jsonl"
        syl_path = ds_dir / "self_teaching_syllabus.jsonl"

        # Filter out broken JSON chunks (health_score >= 0.35 & json_valid == 1) and order by curriculum progression:
        # Easy/foundational high-health anchors first -> high-teaching-priority frontier examples next
        eligible = updated_df[
            (updated_df["json_valid"] == 1) & (updated_df["health_score"] >= 0.35)
        ].copy()
        eligible["curriculum_rank_score"] = (
            0.55 * eligible["health_score"] + 0.45 * eligible["teaching_priority"]
        )
        eligible = eligible.sort_values("curriculum_rank_score", ascending=False)

        with (
            gem_path.open("w", encoding="utf-8") as g_fh,
            msg_path.open("w", encoding="utf-8") as m_fh,
        ):
            for row in eligible.to_dict(orient="records"):
                healed_cats = json.loads(row["healed_categories_json"])
                sys_text = (
                    f"{DEFAULT_SYSTEM_INSTRUCTION} "
                    f"Active domains: {', '.join(healed_cats)}."
                )
                g_fh.write(
                    json.dumps(
                        {
                            "systemInstruction": {
                                "role": "system",
                                "parts": [{"text": sys_text}],
                            },
                            "contents": [
                                {"role": "user", "parts": [{"text": row["user_prompt"]}]},
                                {"role": "model", "parts": [{"text": row["assistant_reply"]}]},
                            ],
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                m_fh.write(
                    json.dumps(
                        {
                            "messages": [
                                {"role": "system", "content": sys_text},
                                {"role": "user", "content": row["user_prompt"]},
                                {"role": "assistant", "content": row["assistant_reply"]},
                            ],
                            "metadata": {
                                "chunk_uid": row["chunk_uid"],
                                "primary_category": row["primary_category"],
                                "healed_categories": healed_cats,
                                "health_score": row["health_score"],
                                "teaching_priority": row["teaching_priority"],
                                "source_path": row["rel_path"],
                            },
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )

        with syl_path.open("w", encoding="utf-8") as s_fh:
            for row in teaching_df.to_dict(orient="records"):
                s_fh.write(json.dumps(row, ensure_ascii=False) + "\n")

        return len(eligible)

    def semantic_parallel_search(
        self,
        query: str,
        vectorizer: VectorizationEngine,
        top_k: int = 5,
        category_filter: str | None = None,
        min_health: float = 0.3,
    ) -> pd.DataFrame:
        """Query across all 3 parallel planes (Vector similarity + DuckDB Metadata + Raw payload) with reward feedback hook."""
        _ = vectorizer.encode_query("check")
        space_dir = self.local_root / "vectors" / vectorizer.space_id
        emb_npy = space_dir / "embeddings.npy"
        uids_json = space_dir / "chunk_uids.json"
        if not emb_npy.exists() or not self.meta_parquet.exists():
            return pd.DataFrame()

        mat = np.load(emb_npy)
        uids = json.loads(uids_json.read_text(encoding="utf-8"))
        if len(uids) == 0:
            return pd.DataFrame()

        q_vec = vectorizer.encode_query(query)
        sims = (mat @ q_vec).astype(np.float32)
        score_df = pd.DataFrame({"chunk_uid": uids, "semantic_similarity": sims})

        con = duckdb.connect()
        con.register("vec_scores", score_df)
        where_cat = (
            f"AND m.healed_categories_json LIKE '%\"{category_filter}\"%'"
            if category_filter
            else ""
        )
        sql = f"""
            SELECT
                v.semantic_similarity,
                ROUND(0.75 * v.semantic_similarity + 0.25 * m.health_score, 4) AS synaptic_rank,
                m.chunk_uid,
                m.primary_category,
                m.healed_categories_json,
                m.platform,
                m.health_score,
                m.teaching_priority,
                m.rel_path,
                m.heading,
                SUBSTR(r.raw_text, 1, 320) AS raw_preview
            FROM vec_scores v
            JOIN read_parquet('{self.meta_parquet}') m USING (chunk_uid)
            JOIN read_parquet('{self.raw_parquet}') r USING (chunk_uid)
            WHERE m.health_score >= {float(min_health)}
            {where_cat}
            ORDER BY synaptic_rank DESC
            LIMIT {int(top_k)}
        """
        return con.execute(sql).df()

    def record_teaching_feedback(self, chunk_uid: str, reward: float) -> None:
        """Closed-loop reinforcement signal: updates chunk reward_ema so future neural rebuilds learn from outcomes."""
        r_clamped = max(0.0, min(1.0, float(reward)))
        with sqlite3.connect(self.sqlite_path, timeout=30.0) as conn:
            conn.execute(
                """
                UPDATE chunks
                SET reward_ema = 0.7 * reward_ema + 0.3 * ?,
                    updated_at = ?
                WHERE chunk_uid = ?
                """,
                (r_clamped, _utc_now(), chunk_uid),
            )
            conn.commit()
