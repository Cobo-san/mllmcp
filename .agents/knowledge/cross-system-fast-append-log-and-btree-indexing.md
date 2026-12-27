---
memory_id: cross-system-fast-append-log-and-btree-indexing
title: "Cross-System O(1) Append Log & Secondary B-Tree Index Architecture"
updated_at: 2026-12-26T21:47:10Z
tags: ["fast-append", "indexing", "sqlite-wal", "dat-ledger", "mllmcp", "volatile-shm"]
---

# Cross-System O(1) Append Log & Secondary B-Tree Index Architecture

## Cross-System O(1) Append & Indexing Stack (`fast_append_indexer.py`)
- **`.dat` Byte-Offset Cursor (`logs/synaptic_save_ledger.idx.json`)**: Stores `{offset, length, sha256}` per `seq` plus `indexed_bytes`, eliminating O(N) full-file scans on every hash-chained append across Termux, Crostini, Colab, `/dev/shm`, Drive, and GitHub Codespaces.
- **Raw Chunk Ledger Cursor (`raw/append_ledger.idx.json`)**: Indexes all 3,538+ `chunk_uid -> [byte_offset, byte_length, sha256]` offsets in `raw/append_ledger.jsonl` for instant delta ingestion.
- **21 SQLite WAL Secondary B-Tree Indexes**: Indexes `(rel_path, heading, version DESC)`, `(primary_category, health_score DESC)`, `sha256`, container `(port, status)` / `(agent_slug, port)`, and `append_log_index(timestamp DESC)` + `append_log_index.parquet`.
- **Nested Router MCP Tool**: Exposes `log_and_index_checkpoint` on `:8020/mcp` and runs automatically on `install_termux_stack.sh` and `start_edge_ai.sh` boot.
