#!/usr/bin/env python3
"""Zero-secret GitHub publisher for https://github.com/ItsaFugazi/mllmcp.git.

Runs from a Colab notebook cell (resolving `gtoken` via `google.colab.userdata` in memory)
or from the terminal when `GITHUB_TOKEN` is exported in the environment.
Never stores credentials in `.git/config`, never echoes secrets, and logs an O(1) indexed `.dat` receipt.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

sys.path.insert(0, "/content")
sys.path.insert(0, "/content/nested_microllm_mcp")

import fast_append_indexer as fai
import synaptic_container_fleet_github as scfg
import synaptic_rebuild_persistence as srp
import synaptic_vault_sync


def publish_mllmcp_repo(
    repo_dir: Path = Path("/content/mllmcp_github_repo"),
    remote_url: str = "https://github.com/ItsaFugazi/mllmcp.git",
    private_repo: bool = False,
) -> dict:
    # Unlock read-only mode temporarily if active so git & receipt writes succeed cleanly
    lock_script = Path("/content/nested_microllm_mcp/lock_verified_readonly.py")
    if lock_script.exists():
        subprocess.run([sys.executable, str(lock_script), "--unlock"], check=False, capture_output=True)

    gh_token = os.environ.get("GITHUB_TOKEN", "").strip() or os.environ.get("GH_TOKEN", "").strip()
    all_secret_vals: list[str] = [v for v in (gh_token, os.environ.get("GEMINI_API_KEY", "").strip()) if v]

    try:
        from google.colab import userdata  # type: ignore

        for s_name in ("gtoken", "gap", "GAP", "GITHUB_TOKEN", "GH_TOKEN", "GITHUB_PAT", "GEMINI_API_KEY", "colabyoyo"):
            try:
                val = userdata.get(s_name)
                if val and str(val).strip():
                    s_val = str(val).strip()
                    all_secret_vals.append(s_val)
                    if not gh_token and (
                        s_name in ("gtoken", "GITHUB_TOKEN", "GH_TOKEN", "GITHUB_PAT")
                        or s_val.startswith(("ghp_", "github_pat_", "gho_"))
                    ):
                        gh_token = s_val
            except Exception:
                continue
    except Exception:
        pass

    if not gh_token:
        raise RuntimeError(
            "Missing GitHub PAT: run inside a connected Colab notebook cell with `gtoken` Notebook access ON, "
            "or pass GITHUB_TOKEN in the environment."
        )

    # 1. Hard Gate: Regex + literal runtime secret scan across all repository files
    secret_audit = scfg.verify_zero_secrets_in_repo(repo_dir, extra_literal_secrets=all_secret_vals)
    if not secret_audit["clean"]:
        raise RuntimeError(f"Zero-Secret Gate blocked push: {json.dumps(secret_audit['leaks'])}")

    # 2. Clean single-commit Git history on `main`
    shutil.rmtree(repo_dir / ".git", ignore_errors=True)

    def _git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", *args], cwd=repo_dir, text=True, capture_output=True, check=True)

    _git("init", "-b", "main")
    _git("config", "user.name", "Synaptic Matrix Forge")
    _git("config", "user.email", "synaptic-forge@users.noreply.github.com")
    _git("add", "-A")
    commit_msg = (
        f"feat(mllmcp): Nested Sub-1B Micro-LLM FastMCP Mesh, O(1) Cross-System Append Indexer "
        f"& 61-Container Synaptic Fleet ({scfg.utc_now()})"
    )
    _git("commit", "-m", commit_msg)
    head_sha = _git("rev-parse", "HEAD").stdout.strip()
    _git("remote", "add", "origin", remote_url)

    # 3. Ensure https://github.com/ItsaFugazi/mllmcp exists via GitHub REST API
    headers = {
        "Authorization": f"Bearer {gh_token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "synaptic-mllmcp-forge",
    }
    repo_created = False
    check_req = urllib.request.Request("https://api.github.com/repos/ItsaFugazi/mllmcp", headers=headers)
    try:
        with urllib.request.urlopen(check_req, timeout=15) as resp:
            repo_meta = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        if err.code == 404:
            create_payload = json.dumps(
                {
                    "name": "mllmcp",
                    "description": (
                        "Nested Sub-1B Quantized Micro-LLM FastMCP Servers, Termux-API Phone Edge Mesh, "
                        "O(1) Cross-System Append Indexer & Synaptic 3-Way Matrix Fleet"
                    ),
                    "private": private_repo,
                    "has_issues": True,
                }
            ).encode("utf-8")
            create_req = urllib.request.Request(
                "https://api.github.com/user/repos",
                data=create_payload,
                method="POST",
                headers={**headers, "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(create_req, timeout=20) as c_resp:
                repo_meta = json.loads(c_resp.read().decode("utf-8"))
            repo_created = True
        else:
            raise

    # 4. Push via ephemeral HTTP extraheader (zero credentials ever written to .git/config)
    b64_auth = base64.b64encode(f"x-access-token:{gh_token}".encode("utf-8")).decode("ascii")
    push_proc = subprocess.run(
        [
            "git",
            "-c",
            f"http.https://github.com/.extraheader=AUTHORIZATION: basic {b64_auth}",
            "push",
            "-u",
            "origin",
            "main",
            "--force",
        ],
        cwd=repo_dir,
        text=True,
        capture_output=True,
        check=False,
    )
    git_cfg_clean = gh_token not in (repo_dir / ".git" / "config").read_text(encoding="utf-8")

    # 5. Export Drive bundle backup + O(1) indexed `.dat` receipt + re-engage read-only lock
    drive_bundle_dir = Path("/content/drive/MyDrive/3way matrix/github_repo_bundle")
    if drive_bundle_dir.parent.exists():
        drive_bundle_dir.mkdir(parents=True, exist_ok=True)
        _git("bundle", "create", str(drive_bundle_dir / "mllmcp_repo.bundle"), "--all")

    receipt = {
        "pushed": push_proc.returncode == 0,
        "repo_created": repo_created,
        "remote_url": remote_url,
        "html_url": repo_meta.get("html_url", "https://github.com/ItsaFugazi/mllmcp"),
        "private": repo_meta.get("private"),
        "branch": "main",
        "commit_sha": head_sha,
        "committed_files": secret_audit["scanned_files"],
        "zero_secret_audit": secret_audit,
        "git_config_token_free": git_cfg_clean,
        "push_returncode": push_proc.returncode,
        "push_stderr_sanitized": synaptic_vault_sync.scrub_secrets(push_proc.stderr.strip()[-400:]),
    }

    ledger = srp.SynapticPersistenceLedger()
    ledger.save_json_metadata(
        filename="github_mllmcp_push_receipt.json",
        payload=receipt,
        component="github_mllmcp_publisher",
        summary=f"Committed & pushed {secret_audit['scanned_files']} zero-secret files to {remote_url} ({head_sha[:7]})",
    )
    idx_report = fai.index_all_systems()
    receipt["cross_system_index_sync"] = {
        "sqlite_btree_indexes": idx_report["sqlite_local_indexes"]["custom_btree_index_count"],
        "dat_indexed_seq": idx_report["dat_offset_index"]["latest_seq"],
        "raw_chunks_indexed": idx_report["raw_chunk_offset_index"]["total_chunks_indexed"],
        "volatile_shm_status": idx_report["volatile_shm_mirror"],
    }
    receipt["dat_chain_verified"] = ledger.verify_dat_chain()["valid_hash_chain"]

    if lock_script.exists():
        subprocess.run([sys.executable, str(lock_script), "--lock"], check=False, capture_output=True)

    return receipt


if __name__ == "__main__":
    print(json.dumps(publish_mllmcp_repo(), indent=2))
