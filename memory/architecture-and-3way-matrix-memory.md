---
memory_id: architecture-and-3way-matrix-memory
title: "3-Way Synaptic Matrix Architecture & Token-Minimization Memory"
updated_at: 2026-12-26T05:22:08Z
tags: ["architecture", "3way-matrix", "token-minimization", "duckdb", "sqlite"]
---

# 3-Way Synaptic Matrix Architecture & Token-Minimization Memory

## Three-Plane Storage Contract
- **Plane 1 — Raw Store**: Append-only `raw/append_ledger.jsonl` + content-addressed blobs + `raw_chunks.parquet`.
- **Plane 2 — Vector Store**: Space-isolated L2-normalized embeddings (`local_minilm_l6_v2_384d` / `gemini-embedding-2`) in `embeddings.npy` + `vectors.parquet`.
- **Plane 3 — Metadata & Neural Store**: `matrix_metadata.sqlite` (WAL mode + busy timeout) + `chunks_metadata.parquet` + `SynapticSelfHealingNet`.

## Token-Minimization Rules
- Execute metadata pre-filtering via DuckDB / SQLite (`0` LLM prompt tokens).
- Deduplicate retrieved chunks with MMR (`max_peer_similarity=0.85`) and compact citation packing (~80% token reduction).
- Persist durable state across `.md` memory files, `.json` metadata registries, and the append-only `synaptic_save_ledger.dat`.
