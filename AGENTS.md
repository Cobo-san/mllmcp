# Gemini API & Synaptic 3-Way Matrix Guidelines

## 1. Gemini API & SDK Rules
- Before writing Gemini API code, check the `geminiDocs` MCP server (`gemini_search_docs` / `gemini_get_doc`).
- For direct documentation lookups, use https://aistudio.google.com/llms.txt as a documentation reference index, or append `.md` to any doc page URL (for example, https://aistudio.google.com/docs/models.md).
- Always use the current Google GenAI SDK (`google-genai` for Python, `@google/genai` for TypeScript/JavaScript). Never use legacy SDKs (`google-generativeai` or `@google/generative-ai`).
- Use the Interactions API (`client.interactions.create` with `previous_interaction_id` for server-side cached multi-turn state) unless a specific feature requires `generateContent`.
- Use current recommended models (`gemini-4-carbon`, `gemini-4-neon`, `gemini-helium`, `gemini-4-hydrogen`, `gemini-embedding-2`) and avoid deprecated models.

## 2. Colab Session Initialization & Secrets Pre-Flight Gate (`gap` / `GAP` & `gtoken`)
- **Required Colab Secrets**: Always resolve the Gemini API key from Colab Secret `gap` / `GAP` (fallback `GEMINI_API_KEY`) and the GitHub token from `gtoken` via `google.colab.userdata`. Never echo raw secret values.
- **Never Initialize Without Secrets**: Before running notebook initialization, Cloud Managed Agent sync, or GitHub push cells (**Section 00**, **Section 12B**), perform a fast pre-flight check verifying `gap` / `GAP` and `gtoken` have **Notebook access** enabled and non-empty values.
- **Stop Immediately If Missing**: If `gap` / `GAP` or `gtoken` is missing or blocked (`SecretNotFoundError` / `NotebookAccessError`), **do not** run initialization or sync cells in a degraded/deferred mode—stop immediately and ask the user to toggle Notebook access ON for `gap` and `gtoken`.

## 3. Database-First Execution & Disabled Discovery/ETL Cells
- **Do Not Re-Run Drive Search / ETL Cells Unless Asked**: Cells that crawl or search Google Drive for Gemini/Antigravity files and re-extract raw assets (Drive vault discovery & 9-domain ETL extraction) are **disabled / archived on-demand cells** (`%%script false --no-raise-error`). Never execute or re-enable them during normal rebuilds or database work unless the user explicitly requests a fresh Drive scan.
- **Work Directly Against the Hydrated Metadata & Vector Database**: After **Section 00** and **Section 0** hydrate `matrix`, `vectorizer`, `chunks_df`, `forge`, and `packer` from `/content/drive/MyDrive/3way matrix`, perform all schema, metadata (SQLite WAL + DuckDB Zstd Parquet), and vectorization (`embeddings.npy` / `gemini-embedding-2` / `local_minilm`) operations directly against the persistent 3-Way Matrix.

## 4. Storage & Token-Minimization Memory Policy
- **3-Plane Storage Stack**:
  1. **Metadata Plane (0 LLM tokens)**: SQLite WAL (`matrix_metadata.sqlite`) + Zstd Parquet queried via DuckDB (`chunks_metadata.parquet`, `model_containers.parquet`, `agent_cluster_containers.parquet`, `cross_project_rebuilds.parquet`).
  2. **Vector Plane (0 API tokens by default)**: Space-isolated L2-normalized float32 `embeddings.npy` (`local_minilm_l6_v2_384d` locally; `gemini_embedding_2_768d` isolated separately).
  3. **Raw Plane (On-Demand Only)**: Zstd `raw_chunks.parquet` + content-addressed SHA-256 blobs + `append_ledger.jsonl`.
- **Token Minimization**: Never dump full files into prompts. Use Progressive Disclosure (`slug + 1-line description`), DuckDB SQL pre-filtering, MMR diversity deduplication (`max_peer_sim=0.85`), and `TokenMinimizedPacker.pack_context(query, token_budget=450)`.

## 5. Ephemeral Colab Persistence Policy (Google Drive + GitHub)
- Because Colab runtimes are temporary, always back up custom `.agents/` skills/plugins/tools/containers and sanitized `~/.gemini/config/mcp_config.json` to `/content/drive/MyDrive/3way matrix/agy_backups/` (with `restore_colab_session.sh`) AND commit them to the GitHub backup repository (`/content/agy_github_backup_repo` + Drive `agy_customizations.bundle`).
- **Notebook Rebuild Layout**: Keep **Section 00 (Pre-Flight & Antigravity Sync)** and **Section 0 (Drive Mount & Session Rebuild)** at the very beginning of the Colab notebook, and a **Final Save Checkpoint** cell at the end (before the Disabled Reference Archive) that audits the `.dat` ledger.
- **Zero-Secret GitHub & Notebook Policy**:
  - Never push secrets, API keys, PATs, or raw cell outputs containing `userdata.get(...)` to GitHub (`https://github.com/ItsaFugazi/rebuild.git`). Delete or sanitize any cell that echoes a raw Colab Secret (`gtoken`, `gap`, `GAP`, `GEMINI_API_KEY`, `colabyoyo`).
  - Export notebooks with all code cell outputs stripped and sources secret-scrubbed (`Synaptic_3Way_Matrix_Rebuild.ipynb`).
  - Before any `git push`, run regex + literal runtime secret scanning (`verify_zero_secrets_in_repo`) across every tracked file and push using an ephemeral `git -c http.https://github.com/.extraheader=...` header (never embed tokens in `.git/config` URLs).

## 6. Markdown Memory (`.md`), JSON Metadata (`.json`) & Append-Only Save Log (`.dat`)
- **Memory Markdown Dir**: `/content/memory` & `/content/.agents/knowledge`
- **Metadata JSON Dir**: `/content/metadata`
- **Append-Only Save Log (`.dat`)**: `/content/logs/synaptic_save_ledger.dat` (hash-chained NDJSON appended on every save)
- **Drive Persistence Mirror**: `/content/drive/MyDrive/3way matrix/persistence_state`

# Gemini API Guidelines

- Before writing Gemini API code, consult the `geminiDocs` MCP server (`gemini_search_docs` / `gemini_get_doc`) or `https://aistudio.google.com/llms.txt`.
- Always use the current Google Gen AI SDK (`google-genai` for Python, `@google/genai` for TypeScript/JavaScript). Never use legacy SDKs (`google-generativeai` or `@google/generative-ai`).
- Use the Interactions API (`client.interactions.create`) for new applications unless a specific feature requires `generateContent`.
- Use current recommended models (see https://aistudio.google.com/docs/models) and avoid deprecated models.

## 4. Markdown Memory (`.md`), JSON Metadata (`.json`) & Append-Only Save Log (`.dat`)
- **Memory Markdown Dir**: `/content/memory` & `/content/.agents/knowledge`
- **Metadata JSON Dir**: `/content/metadata`
- **Append-Only Save Log (`.dat`)**: `/content/logs/synaptic_save_ledger.dat` (hash-chained NDJSON appended on every save)
- **Drive Persistence Mirror**: `/content/drive/MyDrive/3way matrix/persistence_state`
