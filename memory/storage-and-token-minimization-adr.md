---
memory_id: storage-and-token-minimization-adr
title: "Token-Minimized Storage & Dual Ephemeral-Colab Backup ADR"
updated_at: 2026-12-23T19:35:49Z
tags: ["adr", "token-minimization", "drive-backup", "git-bundle"]
---

# Token-Minimized Storage & Dual Ephemeral-Colab Backup ADR

- Saved persistent architecture memory `storage_and_token_minimization_adr` (68 compact tokens).
- Enforces DuckDB 0-token SQL metadata pre-filtering + MMR deduplication (`max_peer_similarity=0.85`).
