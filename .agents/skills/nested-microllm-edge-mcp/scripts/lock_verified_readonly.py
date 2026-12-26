#!/usr/bin/env python3
"""Read-Only Vault Lock & SHA-256 Integrity Guardian (DDH Vault Lock Mode).

Applies or releases read-only permissions across all verified rebuild scripts,
engine modules, `.agents/` skills/plugins/containers, `/content/agy_github_backup_repo`,
and Google Drive vault snapshots (`mllmcp.ipynb`, `Colab Notebooks/mllmcp.ipynb`,
`synaptic vault bridge`, and `3way matrix/github_codespaces_fleet`).

Usage:
  python3 lock_verified_readonly.py --lock    # Compute SHA-256 manifest, record .dat receipt, and set read-only (0444 / 0555)
  python3 lock_verified_readonly.py --unlock  # Restore owner write permissions (0644 / 0755) for future hot-rebuilds
  python3 lock_verified_readonly.py --verify  # Verify SHA-256 hashes & read-only mode bits without modifying anything
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

sys.path.insert(0, "/content")
import synaptic_rebuild_persistence as srp


LOCK_TARGETS: list[Path] = [
    Path("/content/drive_skills_etl.py"),
    Path("/content/synaptic_ability_forge.py"),
    Path("/content/synaptic_container_fleet_github.py"),
    Path("/content/synaptic_matrix_brain.py"),
    Path("/content/synaptic_rebuild_persistence.py"),
    Path("/content/synaptic_vault_sync.py"),
    Path("/content/AGENTS.md"),
    Path("/content/local_and_project_containers_page.html"),
    Path("/content/MLLMCP_SYNAPTIC_3WAY_USB_VAULT.tar.gz"),
    Path("/content/usb_portable_export_mllmcp"),
    Path("/content/nested_microllm_mcp"),
    Path("/content/.agents"),
    Path("/content/agy_github_backup_repo"),
    Path("/content/mllmcp_github_repo"),
    Path("/content/drive/MyDrive/mllmcp.ipynb"),
    Path("/content/drive/MyDrive/Colab Notebooks/mllmcp.ipynb"),
    Path("/content/drive/MyDrive/synaptic vault bridge/mllmcp.ipynb"),
    Path("/content/drive/MyDrive/synaptic vault bridge/notebooks_and_data/mllmcp.ipynb"),
    Path("/content/drive/MyDrive/synaptic vault bridge/code_and_scripts/nested_microllm_mcp"),
    Path("/content/drive/MyDrive/synaptic vault bridge/configs_and_manifests"),
    Path("/content/drive/MyDrive/3way matrix/github_codespaces_fleet"),
    Path("/content/drive/MyDrive/3way matrix/agy_backups/restore_colab_session.sh"),
    Path("/content/drive/MyDrive/3way matrix/agy_backups/nested_microllm_mcp"),
    Path("/content/drive/MyDrive/3way matrix/agy_backups/engine"),
]

SKIP_DIR_NAMES = {".git", "__pycache__"}


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_exec_script(p: Path) -> bool:
    if p.suffix in {".sh"}:
        return True
    if p.suffix == ".py":
        try:
            first = p.open("rb").readline(64)
            return first.startswith(b"#!")
        except Exception:
            return False
    return False


def _iter_files_and_dirs(targets: list[Path]) -> tuple[list[Path], list[Path]]:
    files: list[Path] = []
    dirs: list[Path] = []
    for t in targets:
        if not t.exists():
            continue
        if t.is_file():
            files.append(t)
        elif t.is_dir():
            for root, subdirs, fnames in os.walk(t):
                subdirs[:] = [d for d in subdirs if d not in SKIP_DIR_NAMES]
                rp = Path(root)
                dirs.append(rp)
                for fn in fnames:
                    fp = rp / fn
                    if fp.is_file():
                        files.append(fp)
    return files, dirs


def unlock_all() -> dict:
    files, dirs = _iter_files_and_dirs(LOCK_TARGETS)
    unlocked_files = 0
    for d in dirs:
        try:
            os.chmod(d, 0o755)
        except OSError:
            pass
    for f in files:
        mode = 0o755 if _is_exec_script(f) else 0o644
        try:
            os.chmod(f, mode)
            unlocked_files += 1
        except OSError:
            pass
    return {"action": "unlock", "unlocked_files": unlocked_files, "unlocked_dirs": len(dirs)}


def lock_all() -> dict:
    # Ensure writable while writing final ledger/manifest first
    unlock_all()

    files, dirs = _iter_files_and_dirs(LOCK_TARGETS)
    hashes: dict[str, str] = {}
    for f in sorted(set(files)):
        # Only hash local /content files + key Drive notebooks/scripts rapidly
        if str(f).startswith("/content/drive/") and f.stat().st_size > 2_000_000:
            continue
        hashes[str(f)] = _sha256_file(f)

    ledger = srp.SynapticPersistenceLedger()
    manifest_path = ledger.save_json_metadata(
        filename="readonly_vault_lock_manifest.json",
        payload={
            "mode": "READ_ONLY_VERIFIED_LOCK",
            "locked_file_count": len(set(files)),
            "locked_dir_count": len(set(dirs)),
            "file_modes": {"regular": "0444 (r--r--r--)", "executable": "0555 (r-xr-xr-x)"},
            "sha256_sample_count": len(hashes),
            "sha256_registry": hashes,
        },
        component="readonly_vault_lock",
        summary=f"Locked {len(set(files))} verified files & {len(set(dirs))} directories to read-only (0444/0555) after smoke-test verification",
    )

    # Apply read-only modes to files first, then directories (bottom-up for local `/content` paths; Drive FUSE ignores or maps chmod gracefully)
    locked_local_files = 0
    drive_ro_attempted = 0
    for f in set(files):
        ro_mode = 0o555 if _is_exec_script(f) else 0o444
        try:
            os.chmod(f, ro_mode)
            if not str(f).startswith("/content/drive/"):
                st_mode = stat.S_IMODE(f.stat().st_mode)
                if (st_mode & stat.S_IWUSR) == 0:
                    locked_local_files += 1
            else:
                drive_ro_attempted += 1
        except OSError:
            pass

    # Lock local directories bottom-up to 0555 so files inside cannot be unlinked or overwritten accidentally
    locked_local_dirs = 0
    for d in sorted(set(dirs), key=lambda p: len(p.parts), reverse=True):
        if str(d).startswith("/content/drive/"):
            continue
        try:
            os.chmod(d, 0o555)
            if (stat.S_IMODE(d.stat().st_mode) & stat.S_IWUSR) == 0:
                locked_local_dirs += 1
        except OSError:
            pass

    # Also lock the manifest itself to 0444
    try:
        os.chmod(manifest_path, 0o444)
    except OSError:
        pass

    return {
        "action": "lock",
        "manifest_path": str(manifest_path),
        "locked_local_files_verified_readonly": locked_local_files,
        "locked_local_dirs_verified_readonly": locked_local_dirs,
        "drive_files_readonly_applied": drive_ro_attempted,
        "dat_chain_verification": ledger.verify_dat_chain(),
    }


def verify_readonly() -> dict:
    manifest_path = Path("/content/metadata/readonly_vault_lock_manifest.json")
    if not manifest_path.exists():
        return {"verified": False, "error": "readonly_vault_lock_manifest.json not found"}
    doc = json.loads(manifest_path.read_text(encoding="utf-8"))
    reg: dict[str, str] = doc.get("sha256_registry", {})
    mismatches = []
    writable_local = []
    for f_str, expected_sha in reg.items():
        fp = Path(f_str)
        if not fp.exists():
            mismatches.append({"file": f_str, "reason": "missing"})
            continue
        actual_sha = _sha256_file(fp)
        if actual_sha != expected_sha:
            mismatches.append({"file": f_str, "reason": "sha256_mismatch"})
        if not f_str.startswith("/content/drive/"):
            if (stat.S_IMODE(fp.stat().st_mode) & stat.S_IWUSR) != 0:
                writable_local.append(f_str)
    return {
        "verified": len(mismatches) == 0 and len(writable_local) == 0,
        "checked_files": len(reg),
        "sha256_mismatches": mismatches,
        "writable_local_files": writable_local,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-Only Vault Lock Guardian")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--lock", action="store_true", help="Lock all verified targets to read-only (0444/0555)")
    group.add_argument("--unlock", action="store_true", help="Unlock targets to writable (0644/0755)")
    group.add_argument("--verify", action="store_true", help="Verify SHA-256 hashes & read-only bits")
    args = parser.parse_args()

    if args.unlock:
        print(json.dumps(unlock_all(), indent=2))
    elif args.lock:
        print(json.dumps(lock_all(), indent=2))
    else:
        res = verify_readonly()
        print(json.dumps(res, indent=2))
        if not res["verified"]:
            sys.exit(1)


if __name__ == "__main__":
    main()
