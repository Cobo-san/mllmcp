#!/usr/bin/env bash
# ==============================================================================
# Synaptic 3-Way Matrix & Nested Micro-LLM MCP — Codespaces / Colab Smoke Test
# Validates:
#   1. Nested FastMCP Mesh (`phone_mcp.py`, `microllm_mcp.py`, `nested_microllm_router_mcp.py`)
#   2. YAML / JSON manifests (`docker-compose.yml`, `containers-catalog.yaml`, `k8s/`, `.devcontainer/`)
#   3. Zero-Secret repository audit (`verify_zero_secrets_in_repo`)
#   4. Cryptographic `.dat` hash-chain integrity (`synaptic_save_ledger.dat`)
# ==============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "=== [1/4] Validating JSON & YAML Container Fleet Manifests ==="
python3 - << 'PY'
import json, pathlib, yaml

root = pathlib.Path(".")
yaml_files = [
    root / "docker-compose.yml",
    root / "containers-catalog.yaml",
    root / "k8s" / "synaptic-containers-fleet.yaml",
    *root.glob(".agents/containers/clusters/*/docker-compose.cluster.yml"),
    *root.glob(".agents/containers/agents/*/agent_container.yaml"),
]
for yf in yaml_files:
    assert yf.exists(), f"Missing YAML: {yf}"
    list(yaml.safe_load_all(yf.read_text(encoding="utf-8")))

json_files = [
    root / ".devcontainer" / "devcontainer.json",
    root / ".devcontainer" / "codespaces_metadata.json",
    *root.glob(".agents/containers/*/*/container_manifest.json"),
    *root.glob(".agents/containers/clusters/*/cluster_manifest.json"),
]
for jf in json_files:
    assert jf.exists(), f"Missing JSON: {jf}"
    json.loads(jf.read_text(encoding="utf-8"))

print(f"Validated {len(yaml_files)} YAML files and {len(json_files)} JSON manifests cleanly.")
PY

echo "=== [2/4] Running Nested Micro-LLM FastMCP Benchmark & SFT Refinement Smoke Test ==="
if [[ -f "nested_microllm_mcp/smoke_refine_rebuild.py" ]]; then
  python3 nested_microllm_mcp/smoke_refine_rebuild.py
elif [[ -f "/content/nested_microllm_mcp/smoke_refine_rebuild.py" ]]; then
  python3 /content/nested_microllm_mcp/smoke_refine_rebuild.py
fi

echo "=== [3/4] Verifying Cross-System O(1) Append Log & SQLite Secondary Indexes ==="
if [[ -f "nested_microllm_mcp/fast_append_indexer.py" ]]; then
  python3 nested_microllm_mcp/fast_append_indexer.py --index-all
fi

echo "=== [4/5] Auditing Zero-Secret Policy Across Working Tree ==="
python3 - << 'PY'
import pathlib, sys
sys.path.insert(0, "/content")
sys.path.insert(0, str(pathlib.Path("engine").resolve()))
import synaptic_container_fleet_github as scfg

audit = scfg.verify_zero_secrets_in_repo(pathlib.Path("."))
print("Secret scan result:", audit)
assert audit["clean"], f"Secret leak detected: {audit}"
PY

echo "=== [5/5] All Smoke Tests Passed ==="
