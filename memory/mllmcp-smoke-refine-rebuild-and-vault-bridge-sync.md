---
memory_id: mllmcp-smoke-refine-rebuild-and-vault-bridge-sync
title: "mllmcp \u2014 Nested Sub-1B Micro-LLM Smoke Test, SFT Refining, Hot-Rebuild & Vault Bridge Sync"
updated_at: 2026-12-26T06:30:16Z
tags: ["mllmcp", "01234-microllm", "smoke-test", "sft-refining", "hot-rebuild", "synaptic-vault-bridge"]
---

# mllmcp — Nested Sub-1B Micro-LLM Smoke Test, SFT Refining, Hot-Rebuild & Vault Bridge Sync

## `mllmcp.ipynb` Complete Pipeline & Multi-Vault Locations
- **Primary Notebook**: `/content/drive/MyDrive/mllmcp.ipynb`
- **Colab Folder Copy**: `/content/drive/MyDrive/Colab Notebooks/mllmcp.ipynb`
- **Synaptic Vault Bridge Copies**:
  - `/content/drive/MyDrive/synaptic vault bridge/mllmcp.ipynb`
  - `/content/drive/MyDrive/synaptic vault bridge/notebooks_and_data/mllmcp.ipynb`
  - `/content/drive/MyDrive/synaptic vault bridge/code_and_scripts/nested_microllm_mcp/`
  - `/content/drive/MyDrive/synaptic vault bridge/configs_and_manifests/`
- **Notebook Sections Added**:
  - **Section 7B**: Nested Micro-LLM & Termux-API FastMCP Fleet Builder (`build_nested_microllm_fleet.py`).
  - **Section 7C**: Multi-Domain Smoke Test, Benchmark Diagnostics, YAML/JSON Validation & Sub-1B SFT JSONL Refiner (`smoke_refine_rebuild.py` + `run_codespaces_smoke_test.sh`).
  - **Section 7D**: Iterative Refining & Full Hot-Rebuild Loop across 3-Way Matrix, Colab Folder, and Synaptic Vault Bridge.
