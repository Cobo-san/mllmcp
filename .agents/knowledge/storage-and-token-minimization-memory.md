---
name: storage-and-token-minimization-memory
description: >-
  Authoritative memory for 3-Way Matrix storage, ~80% token-minimization MMR packing, and Colab Drive/GitHub backup restore.
categories: ["automation", "clusters", "knowledge", "models"]
---

# storage-and-token-minimization-memory

Compact Memory (68 tokens):
`Storage=DuckDB+Zstd Parquet(meta/raw)+Float32 L2 NPY(vectors)+SQLite WAL. TokenMin=ProgressiveDisclosure+DuckDBPreFilter+MMR(0.85)+BudgetPacker(450tok)+previous_interaction_id. Persistence=Drive(3way matrix/agy_backups)+GitRepo(/content/agy_github_backup_repo & git bundle).`

```json
{
  "storage_engine": {
    "plane_1_raw": "Zstd Parquet (raw_chunks.parquet) + SHA-256 blobs + append_ledger.jsonl",
    "plane_2_vectors": "Memory-mapped float32 L2-normalized embeddings.npy (local_minilm_l6_v2_384d, 0 API tokens; optional gemini_embedding_2_768d isolated)",
    "plane_3_metadata": "SQLite WAL (matrix_metadata.sqlite) + DuckDB over Zstd Parquet tables (0 LLM tokens for SQL pre-filtering)"
  },
  "token_minimization_strategy": [
    "1. Progressive disclosure: expose only slug + 1-line description (~18 tokens) until a skill/tool/container is invoked.",
    "2. DuckDB SQL metadata pre-filtering (category, platform, health_score >= 0.50) at 0 LLM token cost.",
    "3. Maximal Marginal Relevance (MMR, max_peer_similarity=0.85) to eliminate redundant chunks.",
    "4. Compact citation packing via TokenMinimizedPacker.pack_context(token_budget=450) (~80% token reduction measured on this corpus: 342 vs 1700 tokens).",
    "5. Gemini Interactions API stateful chaining via previous_interaction_id to avoid resending chat history."
  ],
  "ephemeral_colab_persistence": {
    "google_drive_vault": "/content/drive/MyDrive/3way matrix/agy_backups/",
    "restore_script": "/content/drive/MyDrive/3way matrix/agy_backups/restore_colab_session.sh",
    "github_staging_repo": "/content/agy_github_backup_repo",
    "git_portable_bundle": "/content/drive/MyDrive/3way matrix/github_repo_bundle/agy_customizations.bundle"
  }
}
```
