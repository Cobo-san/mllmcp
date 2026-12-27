---
name: skill-creator
description: >-
  Creates, validates, vectorizes, and persists new skills, tools, extensions, agents, models, and cluster containers into .agents and the 3way matrix database.
---

# skill-creator

Use this skill whenever the user asks to create, scaffold, validate, or persist a new Antigravity/Gemini **skill**, **knowledge document**, **tool**, **extension/plugin**, **agent**, **model container**, or **agent cluster container**.

## Workflow
1. Call `SynapticAbilityForge.create_entity(...)` (or run `./scripts/run_helper.py`) with `entity_type`, `name`, `description`, `body`, and `primary_category`.
2. Verify that files landed in `/content/.agents/` and `/content/drive/MyDrive/3way matrix/forge/`.
3. For extensions/plugins, validate structure with `agy plugin validate /content/.agents/plugins/<slug>`.
4. Confirm the new `chunk_uid` is indexed in `matrix_metadata.sqlite`, `embeddings.npy`, and `append_ledger.jsonl`.
