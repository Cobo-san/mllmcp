# Gemini API & Synaptic 3-Way Matrix Guidelines

## 1. Gemini API & SDK Rules
- Before writing Gemini API code, check the `geminiDocs` MCP server (`gemini_search_docs` / `gemini_get_doc`).
- For direct documentation lookups, use https://aistudio.google.com/llms.txt as a documentation reference index, or append `.md` to any doc page URL (for example, https://aistudio.google.com/docs/models.md).
- Always use the current Google GenAI SDK (`google-genai` for Python, `@google/genai` for TypeScript/JavaScript). Never use legacy SDKs (`google-generativeai` or `@google/generative-ai`).
- Use the Interactions API (`client.interactions.create` with `previous_interaction_id` for server-side cached multi-turn state) unless a specific feature requires `generateContent`.
- Use current recommended models (`gemini-4-carbon`, `gemini-4-neon`, `gemini-helium`, `gemini-4-hydrogen`, `gemini-embedding-2`) and avoid deprecated models.

## 2. Storage & Token-Minimization Memory Policy
- **3-Plane Storage Stack**:
  1. **Metadata Plane (0 LLM tokens)**: SQLite WAL (`matrix_metadata.sqlite`) + Zstd Parquet queried via DuckDB (`chunks_metadata.parquet`, `model_containers.parquet`, `agent_cluster_containers.parquet`, `cross_project_rebuilds.parquet`).
  2. **Vector Plane (0 API tokens by default)**: Space-isolated L2-normalized float32 `embeddings.npy` (`local_minilm_l6_v2_384d` locally; `gemini_embedding_2_768d` isolated separately).
  3. **Raw Plane (On-Demand Only)**: Zstd `raw_chunks.parquet` + content-addressed SHA-256 blobs + `append_ledger.jsonl`.
- **Token Minimization**: Never dump full files into prompts. Use Progressive Disclosure (`slug + 1-line description`), DuckDB SQL pre-filtering, MMR diversity deduplication (`max_peer_sim=0.85`), and `TokenMinimizedPacker.pack_context(query, token_budget=450)`.

## 3. Ephemeral Colab Persistence Policy (Google Drive + GitHub)
- Because Colab runtimes are temporary, always back up custom `.agents/` skills/plugins/tools/containers and sanitized `~/.gemini/config/mcp_config.json` to `/content/drive/MyDrive/3way matrix/agy_backups/` (with `restore_colab_session.sh`) AND commit them to the GitHub backup repository (`/content/agy_github_backup_repo` + Drive `agy_customizations.bundle`).
- **Notebook Rebuild Layout**: Keep a labeled **Section 0 (Drive Mount & Session Rebuild)** cell at the very beginning of the Colab notebook (never scatter unlabeled `drive.mount` cells mid-notebook) and a **Final Save Checkpoint** cell at the end that audits the `.dat` ledger.
- **Zero-Secret GitHub & Notebook Policy**:
  - Never push secrets, API keys, PATs, or raw cell outputs containing `userdata.get(...)` to GitHub (`https://github.com/ItsaFugazi/rebuild.git`). Delete or sanitize any cell that echoes a raw Colab Secret (`gtoken`, `GAP`, `GEMINI_API_KEY`, `colabyoyo`).
  - Export notebooks with all code cell outputs stripped and sources secret-scrubbed (`Synaptic_3Way_Matrix_Rebuild.ipynb`).
  - Before any `git push`, run regex + literal runtime secret scanning (`verify_zero_secrets_in_repo`) across every tracked file and push using an ephemeral `git -c http.https://github.com/.extraheader=...` header (never embed tokens in `.git/config` URLs).

## 4. Markdown Memory (`.md`), JSON Metadata (`.json`) & Append-Only Save Log (`.dat`)
- **Memory Markdown Dir**: `/content/memory` & `/content/.agents/knowledge`
- **Metadata JSON Dir**: `/content/metadata`
- **Append-Only Save Log (`.dat`)**: `/content/logs/synaptic_save_ledger.dat` (hash-chained NDJSON appended on every save)
- **Drive Persistence Mirror**: `/content/drive/MyDrive/3way matrix/persistence_state`
- **Every Save Appends `.dat` & Preserves Edits**: Every `.md` memory write, `.json` metadata write, container rebuild, and backup must append a hash-chained record to `synaptic_save_ledger.dat` (local + Drive). When running `restore_colab_session.sh`, preserve newer `/content/*.py` edits before syncing back to Drive `agy_backups/engine/`.
- **SQLite & Cold-Start Safety**: Never hold an outer SQLite write transaction open across `forge.create_*` calls (use short autocommit connections with `timeout=30.0`), never copy `-wal`/`-shm` sidecars from Google Drive, and rehydrate missing local `raw/blobs/` from `raw_chunks.parquet` on cold starts.
