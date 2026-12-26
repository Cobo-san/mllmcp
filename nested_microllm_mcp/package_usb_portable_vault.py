#!/usr/bin/env python3
"""Air-Gapped Portable USB Staging & Sync Exporter (`mllmcp` + Full 3-Way Matrix DB + All External Directories).

Because Google Colab runs inside a remote cloud VM without direct pass-through to a local
physical USB port, this script builds a complete, self-contained, zero-secret **Portable USB Tree**
AND compressed tar.zst/tar.gz archive, stages it locally + on Google Drive (`USB_PORTABLE_EXPORT_MLLMCP/`),
auto-copies to any mounted physical USB path (`/media/*`, `/mnt/usb*`, or `USB_MOUNT_PATH`),
and generates one-command **Linux / Crostini / Termux** (`sync_to_usb.sh`) and **Windows PowerShell**
(`Sync-ToUSBDrive.ps1`) flashers with SHA-256 verification and read-only (`chmod 444` / `attrib +R`) protection.

Contents Packaged into the Portable USB Tree:
  1. `01_notebooks/` — `mllmcp.ipynb`, `Synaptic_3Way_Matrix_Rebuild.ipynb`, `Synaptic_Vault_Bridge_Rebuild_2026-12-25.ipynb`, and `local_and_project_containers_page.html`
  2. `02_database_3way_matrix/` — Complete `/content/3way_matrix_local` database:
     - `metadata/` (`matrix_metadata.sqlite` WAL-checkpointed + all 10 DuckDB Zstd `.parquet` tables)
     - `vectors/` (`embeddings.npy`, `vectors.parquet` across isolated embedding spaces)
     - `raw/` (`append_ledger.jsonl`, `raw_chunks.parquet`, content-addressed `blobs/`)
     - `neural/` (`self_healing_brain.pt`, `training_metrics.jsonl`)
     - `datasets/` (`curriculum_gemini_sft_train.jsonl`, `curriculum_messages_sft_train.jsonl`, `microllm_router_sft_refined.jsonl`, `self_teaching_syllabus.jsonl`)
  3. `03_repo_and_containers/` — Complete `/content/agy_github_backup_repo` + `agy_customizations.bundle` (`22` model containers, `19` agent containers, `20` cluster containers with `source_docs/`, `docker-compose.yml`, `k8s/`, `.devcontainer/`, `scripts/`)
  4. `04_engine_and_nested_microllm/` — All `/content/*.py` engine modules, `AGENTS.md`, `restore_colab_session.sh`, `/content/.agents/`, `/content/nested_microllm_mcp/`, `/content/memory/*.md`, `/content/metadata/*.json`, and `/content/logs/synaptic_save_ledger.dat`
  5. `05_external_drive_directories/` — All external Google Drive source directories & extracted `.md` / `.txt` / `.dat` blueprints used across the rebuild:
     - `01234_microllm/` (`01234 microllm.pdf`, extracted pin docs)
     - `QENTA-PRIME_Project_Sources/`
     - `HyperV_Architect/`
     - `tunnel-agent/`
     - `under_the_bridge/` (`Dual-Space Vector Schema.pdf`)
     - `cobo-san_build_blueprints/` (`Locutus_master_final.dat`, manifests, `freebsd_*_plan.md`, `ddh_nvme_*_blueprint.md`)
     - `living_repository_cobo_san/` (all `.md`, `.py`, `.json`, `.yml`, `.sh` blueprints)
     - `living_repository_dat_link_extracted/` (all extracted `.dat`, `.md`, `.txt` payloads from `.dat link`)
     - `ServerConfigExport_LOCUTUS_configs/` (all DSCv3/Automation_Recovery, IPConfig, CSVs, VHDX metadata — skipping 9.6GB binary Windows driver CABs)
     - `synaptic_vault_bridge/` (rules, index/delta JSONs, `qenta_hub_repo`, `vault_mcp_server.py`, `copy_indexed_to_bridge.sh`)
  6. `06_usb_flash_and_verify_scripts/` — `sync_to_usb.sh`, `Sync-ToUSBDrive.ps1`, `restore_from_usb.sh`, and `USB_SHA256_MANIFEST.json`.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tarfile

sys.path.insert(0, "/content")
sys.path.insert(0, "/content/nested_microllm_mcp")

from ingest_missing_drive_cluster_stacks import extract_text_from_drive_file
import synaptic_container_fleet_github as scfg
import synaptic_rebuild_persistence as srp


LOCAL_USB_STAGE = Path("/content/usb_portable_export_mllmcp")
DRIVE_MYDRIVE = Path("/content/drive/MyDrive")
DRIVE_USB_MIRRORS = [
    DRIVE_MYDRIVE / "USB_PORTABLE_EXPORT_MLLMCP",
    DRIVE_MYDRIVE / "synaptic vault bridge" / "USB_PORTABLE_EXPORT_MLLMCP",
]


def _copy_file_safe(src: Path, dst: Path) -> bool:
    if not src.exists() or not src.is_file():
        return False
    # Skip Google Docs 176-byte shortcut stubs (.gdoc / .gsheet / .gprj) that throw EOPNOTSUPP or hold no offline bytes
    if src.suffix.lower() in {".gdoc", ".gsheet", ".gslides", ".gprj"}:
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def _copy_tree_filtered(
    src_dir: Path,
    dst_dir: Path,
    exclude_dirs: set[str] | None = None,
    max_file_bytes: int = 120 * 1024 * 1024,
) -> int:
    if not src_dir.exists() or not src_dir.is_dir():
        return 0
    ex = exclude_dirs or set()
    copied = 0
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = [d for d in dirs if d not in ex and not d.startswith("__pycache__")]
        rel_root = Path(root).relative_to(src_dir)
        for fn in files:
            if fn.endswith(("-wal", "-shm", ".pyc", ".gdoc", ".gsheet", ".gprj")):
                continue
            sp = Path(root) / fn
            try:
                if not sp.is_file() or sp.stat().st_size > max_file_bytes:
                    continue
            except OSError:
                continue
            dp = dst_dir / rel_root / fn
            dp.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sp, dp)
            copied += 1
    return copied


def _checkpoint_sqlite_wal(sqlite_path: Path) -> None:
    if sqlite_path.exists():
        with sqlite3.connect(sqlite_path, timeout=30.0) as conn:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            conn.commit()


def build_usb_package() -> dict:
    if LOCAL_USB_STAGE.exists():
        # Ensure writable if previously locked
        for r, ds, fs in os.walk(LOCAL_USB_STAGE):
            try:
                os.chmod(r, 0o755)
            except OSError:
                pass
            for fn in fs:
                try:
                    os.chmod(Path(r) / fn, 0o644)
                except OSError:
                    pass
        shutil.rmtree(LOCAL_USB_STAGE)

    LOCAL_USB_STAGE.mkdir(parents=True, exist_ok=True)

    # Checkpoint SQLite WAL before copying database
    _checkpoint_sqlite_wal(Path("/content/3way_matrix_local/metadata/matrix_metadata.sqlite"))

    counts: dict[str, int] = {}

    # 1. 01_notebooks
    nb_dir = LOCAL_USB_STAGE / "01_notebooks"
    nb_sources = [
        DRIVE_MYDRIVE / "mllmcp.ipynb",
        Path("/content/agy_github_backup_repo/Synaptic_3Way_Matrix_Rebuild.ipynb"),
        DRIVE_MYDRIVE / "synaptic vault bridge" / "notebooks_and_data" / "Synaptic_Vault_Bridge_Rebuild_2026-12-25.ipynb",
        Path("/content/local_and_project_containers_page.html"),
    ]
    counts["01_notebooks"] = sum(1 for s in nb_sources if _copy_file_safe(s, nb_dir / s.name))

    # 2. 02_database_3way_matrix (copy SQLite + 10 DuckDB Parquets + Vectors + Neural + Datasets + Raw Parquets/Ledger; raw_chunks.parquet already embeds every raw blob so we skip 3,535 tiny FUSE blob files!)
    db_dir = LOCAL_USB_STAGE / "02_database_3way_matrix"
    counts["02_database_3way_matrix"] = _copy_tree_filtered(
        Path("/content/3way_matrix_local"),
        db_dir,
        exclude_dirs={"blobs"},
        max_file_bytes=250 * 1024 * 1024,
    )
    # Include every linked content-addressed raw blob as one archive (fast on Drive FUSE, nothing omitted)
    import tarfile
    blobs_src = Path("/content/3way_matrix_local/raw/blobs")
    if blobs_src.is_dir():
        blobs_tar = db_dir / "raw" / "blobs_all.tar.gz"
        blobs_tar.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(blobs_tar, "w:gz") as tf:
            tf.add(blobs_src, arcname="blobs")
        counts["02_database_3way_matrix"] += 1

    # 3. 03_repo_and_containers
    repo_dst = LOCAL_USB_STAGE / "03_repo_and_containers" / "agy_github_backup_repo"
    c_repo = _copy_tree_filtered(
        Path("/content/agy_github_backup_repo"),
        repo_dst,
        exclude_dirs={".git"},
    )
    bundle_src = DRIVE_MYDRIVE / "3way matrix" / "github_repo_bundle" / "agy_customizations.bundle"
    if _copy_file_safe(bundle_src, LOCAL_USB_STAGE / "03_repo_and_containers" / "agy_customizations.bundle"):
        c_repo += 1
    counts["03_repo_and_containers"] = c_repo

    # 4. 04_engine_and_nested_microllm
    eng_dst = LOCAL_USB_STAGE / "04_engine_and_nested_microllm"
    c_eng = 0
    for py in sorted(Path("/content").glob("*.py")):
        if _copy_file_safe(py, eng_dst / "engine" / py.name):
            c_eng += 1
    for root_doc in (Path("/content/AGENTS.md"), Path("/content/agy_github_backup_repo/restore_colab_session.sh")):
        if _copy_file_safe(root_doc, eng_dst / root_doc.name):
            c_eng += 1
    c_eng += _copy_tree_filtered(Path("/content/nested_microllm_mcp"), eng_dst / "nested_microllm_mcp")
    c_eng += _copy_tree_filtered(Path("/content/.agents"), eng_dst / ".agents")
    c_eng += _copy_tree_filtered(Path("/content/memory"), eng_dst / "memory")
    c_eng += _copy_tree_filtered(Path("/content/metadata"), eng_dst / "metadata")
    c_eng += _copy_tree_filtered(Path("/content/logs"), eng_dst / "logs")
    counts["04_engine_and_nested_microllm"] = c_eng

    # 5. 05_external_drive_directories
    ext_dst = LOCAL_USB_STAGE / "05_external_drive_directories"
    c_ext = 0
    if _copy_file_safe(DRIVE_MYDRIVE / "01234 microllm.pdf", ext_dst / "01234_microllm" / "01234 microllm.pdf"):
        c_ext += 1
    for md_root in sorted(DRIVE_MYDRIVE.glob("*blueprint*.md")) + sorted(DRIVE_MYDRIVE.glob("freebsd_*.md")) + [
        DRIVE_MYDRIVE / "cluster_agent_org_chart.md",
        DRIVE_MYDRIVE / "cobo_docker_containerization_plan.md",
        DRIVE_MYDRIVE / "cobo-san_manifest.json",
        DRIVE_MYDRIVE / "Agent.md",
    ]:
        if _copy_file_safe(md_root, ext_dst / "mydrive_root_blueprints" / md_root.name):
            c_ext += 1

    ext_folder_pairs = [
        (DRIVE_MYDRIVE / "QENTA-PRIME Project Sources", ext_dst / "QENTA-PRIME_Project_Sources", set()),
        (DRIVE_MYDRIVE / "HyperV_Architect", ext_dst / "HyperV_Architect", set()),
        (DRIVE_MYDRIVE / "tunnel-agent", ext_dst / "tunnel-agent", {"node_modules", ".git"}),
        (DRIVE_MYDRIVE / "under the bridge", ext_dst / "under_the_bridge", set()),
        (
            DRIVE_MYDRIVE / "cobo-san build documents" / "04_System_Manifests_and_Blueprints",
            ext_dst / "cobo-san_04_System_Manifests_and_Blueprints",
            set(),
        ),
        (
            DRIVE_MYDRIVE / "ServerConfigExport_LOCUTUS_20260618_005816",
            ext_dst / "ServerConfigExport_LOCUTUS_configs",
            {"Drivers"},  # Skip 9.6GB binary driver CAB dump while preserving all configs/CSVs/DSCv3/VHDX metadata
        ),
        (
            DRIVE_MYDRIVE / "Antigravity_Gemini_Cloud_Vault" / "living_repository" / "cobo-san",
            ext_dst / "living_repository_cobo_san",
            set(),
        ),
        (
            DRIVE_MYDRIVE / "synaptic vault bridge",
            ext_dst / "synaptic_vault_bridge",
            {"USB_PORTABLE_EXPORT_MLLMCP", "binaries_and_archives"},
        ),
    ]
    for s_dir, d_dir, excl in ext_folder_pairs:
        c_ext += _copy_tree_filtered(s_dir, d_dir, exclude_dirs=excl, max_file_bytes=25 * 1024 * 1024)

    # Extract all .dat.docx / .md.docx / .txt payloads from living_repository/.dat link into clean plain-text .dat / .md / .txt files!
    dat_link_dir = DRIVE_MYDRIVE / "Antigravity_Gemini_Cloud_Vault" / "living_repository" / ".dat link"
    dat_out_dir = ext_dst / "living_repository_dat_link_extracted"
    dat_out_dir.mkdir(parents=True, exist_ok=True)
    if dat_link_dir.exists():
        for item in sorted(dat_link_dir.iterdir()):
            if not item.is_file():
                continue
            low = item.name.lower()
            if low.endswith((".dat.docx", ".md.docx", ".ps1.docx")):
                clean_name = item.name[:-5]  # Strip trailing .docx -> leaves clean .dat, .md, .ps1
                txt = extract_text_from_drive_file(item)
                if txt:
                    (dat_out_dir / clean_name).write_text(txt + "\n", encoding="utf-8")
                    c_ext += 1
            elif low.endswith((".txt", ".dat", ".md", ".json")) and item.stat().st_size < 2 * 1024 * 1024:
                if _copy_file_safe(item, dat_out_dir / item.name):
                    c_ext += 1
    counts["05_external_drive_directories"] = c_ext

    # Scrub any accidental secrets from external Drive files copied into 05_external_drive_directories
    audit_pre = scfg.verify_zero_secrets_in_repo(LOCAL_USB_STAGE)
    if not audit_pre["clean"]:
        for leak in audit_pre["leaks"]:
            lp = LOCAL_USB_STAGE / leak["file"]
            if lp.exists() and lp.is_file():
                scrubbed = scfg.synaptic_vault_sync.scrub_secrets(lp.read_text(encoding="utf-8", errors="ignore"))
                lp.write_text(scrubbed, encoding="utf-8")

    # 6. 06_usb_flash_and_verify_scripts + SHA-256 Manifest
    usb_scripts_dir = LOCAL_USB_STAGE / "06_usb_flash_and_verify_scripts"
    usb_scripts_dir.mkdir(parents=True, exist_ok=True)

    sync_sh = """#!/usr/bin/env bash
# Copy & Verify Complete mllmcp + 3-Way Matrix DB + External Directories to a Mounted USB Drive (Linux / Crostini / Termux)
# Usage: ./sync_to_usb.sh /media/$USER/MY_USB [--readonly]
set -euo pipefail

USB_DEST="${1:-}"
RO_FLAG="${2:-}"
SRC_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ -z "$USB_DEST" ]]; then
  echo "Usage: $0 <mounted-usb-path> [--readonly]"
  exit 1
fi

TARGET_DIR="${USB_DEST%/}/MLLMCP_SYNAPTIC_3WAY_USB_VAULT"
echo "[1/3] Syncing portable vault from ${SRC_ROOT} -> ${TARGET_DIR} ..."
mkdir -p "$TARGET_DIR"
cp -rf "${SRC_ROOT}/." "$TARGET_DIR/"

echo "[2/3] Verifying SHA-256 integrity on USB target ..."
python3 - "$TARGET_DIR" << 'PY'
import hashlib, json, pathlib, sys
root = pathlib.Path(sys.argv[1])
manifest = json.loads((root / "06_usb_flash_and_verify_scripts" / "USB_SHA256_MANIFEST.json").read_text())
checked = 0
for rel, expected in manifest["files"].items():
    fp = root / rel
    assert fp.exists(), f"Missing file on USB: {rel}"
    h = hashlib.sha256(fp.read_bytes()).hexdigest()
    assert h == expected, f"SHA-256 mismatch on USB for {rel}"
    checked += 1
print(f"Verified {checked} files on USB with 100% SHA-256 match.")
PY

if [[ "$RO_FLAG" == "--readonly" ]]; then
  echo "[3/3] Applying read-only protection (chmod a-w) on USB vault ..."
  chmod -R a-w "$TARGET_DIR" || true
fi
echo "USB Sync & Verification Complete: $TARGET_DIR"
"""

    sync_ps1 = """# Copy & Verify Complete mllmcp + 3-Way Matrix DB + External Directories to a Windows USB Drive
# Usage: .\\Sync-ToUSBDrive.ps1 -UsbDriveLetter "E:" -ReadOnly
param(
    [Parameter(Mandatory=$true)][string]$UsbDriveLetter,
    [switch]$ReadOnly
)
$ErrorActionPreference = "Stop"
$SrcRoot = Split-Path -Parent $PSScriptRoot
$DriveRoot = $UsbDriveLetter.TrimEnd('\\')
$TargetDir = Join-Path $DriveRoot "MLLMCP_SYNAPTIC_3WAY_USB_VAULT"

Write-Host "[1/3] Mirroring MLLMCP + 3-Way Matrix DB + External Directories to $TargetDir ..."
New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
robocopy $SrcRoot $TargetDir /MIR /R:2 /W:2 /NFL /NDL | Out-Null

Write-Host "[2/3] Verifying SHA-256 checksums on USB ..."
$ManifestPath = Join-Path $TargetDir "06_usb_flash_and_verify_scripts\\USB_SHA256_MANIFEST.json"
$Manifest = Get-Content $ManifestPath -Raw | ConvertFrom-Json
$Count = 0
foreach ($Prop in $Manifest.files.PSObject.Properties) {
    $FilePath = Join-Path $TargetDir ($Prop.Name -replace '/', '\\')
    if (-not (Test-Path $FilePath)) { throw "Missing USB file: $FilePath" }
    $Actual = (Get-FileHash -Path $FilePath -Algorithm SHA256).Hash.ToLower()
    if ($Actual -ne $Prop.Value) { throw "SHA-256 mismatch on $FilePath" }
    $Count++
}
Write-Host "Verified $Count files on USB with 100% SHA-256 match!"

if ($ReadOnly) {
    Write-Host "[3/3] Setting Read-Only (+R) attribute across USB vault ..."
    Get-ChildItem -Path $TargetDir -Recurse -File | ForEach-Object { $_.IsReadOnly = $true }
}
Write-Host "Done: $TargetDir"
"""

    restore_usb_sh = """#!/usr/bin/env bash
# Cold-Start Restore of Colab / Linux Workspace Directly From Portable USB Vault
set -euo pipefail
USB_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p /content/3way_matrix_local /content/agy_github_backup_repo /content/nested_microllm_mcp /content/.agents /content/memory /content/metadata /content/logs
cp -rf "${USB_ROOT}/02_database_3way_matrix/." /content/3way_matrix_local/
[ -f /content/3way_matrix_local/raw/blobs_all.tar.gz ] && tar -xzf /content/3way_matrix_local/raw/blobs_all.tar.gz -C /content/3way_matrix_local/raw/
cp -rf "${USB_ROOT}/03_repo_and_containers/agy_github_backup_repo/." /content/agy_github_backup_repo/
cp -rf "${USB_ROOT}/04_engine_and_nested_microllm/engine/"*.py /content/
cp -f  "${USB_ROOT}/04_engine_and_nested_microllm/AGENTS.md" /content/AGENTS.md
cp -rf "${USB_ROOT}/04_engine_and_nested_microllm/nested_microllm_mcp/." /content/nested_microllm_mcp/
cp -rf "${USB_ROOT}/04_engine_and_nested_microllm/.agents/." /content/.agents/
cp -rf "${USB_ROOT}/04_engine_and_nested_microllm/memory/." /content/memory/
cp -rf "${USB_ROOT}/04_engine_and_nested_microllm/metadata/." /content/metadata/
cp -rf "${USB_ROOT}/04_engine_and_nested_microllm/logs/." /content/logs/
echo "Workspace, 3-Way Matrix DB, Containers & Nested Micro-LLM MCP fully restored from USB!"
"""

    (usb_scripts_dir / "sync_to_usb.sh").write_text(sync_sh, encoding="utf-8")
    (usb_scripts_dir / "Sync-ToUSBDrive.ps1").write_text(sync_ps1, encoding="utf-8")
    (usb_scripts_dir / "restore_from_usb.sh").write_text(restore_usb_sh, encoding="utf-8")
    os.chmod(usb_scripts_dir / "sync_to_usb.sh", 0o755)
    os.chmod(usb_scripts_dir / "restore_from_usb.sh", 0o755)

    # Compute full SHA-256 manifest of every file in the USB package
    sha_files: dict[str, str] = {}
    total_bytes = 0
    for r, _, fs in os.walk(LOCAL_USB_STAGE):
        for fn in sorted(fs):
            fp = Path(r) / fn
            rel = fp.relative_to(LOCAL_USB_STAGE).as_posix()
            if rel == "06_usb_flash_and_verify_scripts/USB_SHA256_MANIFEST.json":
                continue
            data = fp.read_bytes()
            total_bytes += len(data)
            sha_files[rel] = hashlib.sha256(data).hexdigest()

    manifest_doc = {
        "package_name": "MLLMCP_SYNAPTIC_3WAY_USB_VAULT",
        "generated_at": scfg.utc_now(),
        "section_file_counts": counts,
        "total_files": len(sha_files),
        "total_bytes": total_bytes,
        "files": sha_files,
    }
    (usb_scripts_dir / "USB_SHA256_MANIFEST.json").write_text(
        json.dumps(manifest_doc, indent=2) + "\n",
        encoding="utf-8",
    )
    counts["06_usb_flash_and_verify_scripts"] = 4

    # Final Zero-Secret Audit across entire USB export tree
    usb_secret_audit = scfg.verify_zero_secrets_in_repo(LOCAL_USB_STAGE)
    if not usb_secret_audit["clean"]:
        raise RuntimeError(f"Secret audit failed on USB staging tree: {usb_secret_audit}")

    # Create single-file compressed archive (.tar.gz) for fast 1-click USB download or flash
    tar_local = Path("/content/MLLMCP_SYNAPTIC_3WAY_USB_VAULT.tar.gz")
    with tarfile.open(tar_local, "w:gz") as tf:
        tf.add(LOCAL_USB_STAGE, arcname="MLLMCP_SYNAPTIC_3WAY_USB_VAULT")
    tar_sha256 = hashlib.sha256(tar_local.read_bytes()).hexdigest()

    # 07_full_binaries: zero-data-loss — hardlink full LOCUTUS Drivers cache (9.6GB) into USB/PC stage.
    # Kept out of the Drive .tar.gz because the originals already live on Drive (cloud copy).
    drv_cache = Path("/content/usb_full_binaries_cache/LOCUTUS_Drivers")
    if drv_cache.is_dir():
        shutil.copytree(drv_cache, LOCAL_USB_STAGE / "07_full_binaries" / "LOCUTUS_Drivers",
                        copy_function=os.link, dirs_exist_ok=True)
        counts["07_full_binaries"] = sum(len(f) for _, _, f in os.walk(drv_cache))

    # Mirror single-file .tar.gz archive + SHA-256 + README + flash scripts to Google Drive & synaptic vault bridge
    # (Avoids copying 2,000+ loose files over Google Drive FUSE while keeping 100% of the USB vault in the verified .tar.gz + local stage!)
    mirrored_locations: list[str] = []
    for dm in DRIVE_USB_MIRRORS:
        if dm.parent.exists():
            dm.mkdir(parents=True, exist_ok=True)
            shutil.copy2(tar_local, dm / tar_local.name)
            (dm / f"{tar_local.name}.sha256").write_text(f"{tar_sha256}  {tar_local.name}\n", encoding="utf-8")
            shutil.copy2(tar_local, dm.parent / tar_local.name)
            (dm.parent / f"{tar_local.name}.sha256").write_text(f"{tar_sha256}  {tar_local.name}\n", encoding="utf-8")
            # Also copy the flash/verify scripts & notebooks directly alongside the archive for instant access
            shutil.copytree(usb_scripts_dir, dm / "06_usb_flash_and_verify_scripts", dirs_exist_ok=True)
            shutil.copytree(nb_dir, dm / "01_notebooks", dirs_exist_ok=True)
            mirrored_locations.append(str(dm))

    # Also check if a physical USB mount exists at USB_MOUNT_PATH or /media/* or /mnt/usb*
    detected_usb_mounts: list[Path] = []
    env_usb = os.environ.get("USB_MOUNT_PATH", "").strip()
    if env_usb and Path(env_usb).exists():
        detected_usb_mounts.append(Path(env_usb))
    for probe_root in (Path("/media"), Path("/mnt")):
        if probe_root.exists():
            for child in probe_root.iterdir():
                if child.is_dir() and any(k in child.name.lower() for k in ("usb", "sd", " portable", "vault")):
                    detected_usb_mounts.append(child)

    flashed_physical_usb: list[str] = []
    for usb_mnt in detected_usb_mounts:
        proc = subprocess.run(
            ["bash", str(usb_scripts_dir / "sync_to_usb.sh"), str(usb_mnt), "--readonly"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            flashed_physical_usb.append(str(usb_mnt))

    ledger = srp.SynapticPersistenceLedger()
    ledger.save_json_metadata(
        filename="usb_portable_vault_export_receipt.json",
        payload={
            "local_usb_stage": str(LOCAL_USB_STAGE),
            "tar_gz_archive": str(tar_local),
            "tar_gz_bytes": tar_local.stat().st_size,
            "tar_gz_sha256": tar_sha256,
            "drive_usb_mirrors": mirrored_locations,
            "flashed_physical_usb_mounts": flashed_physical_usb,
            "section_file_counts": counts,
            "total_files": len(sha_files),
            "total_uncompressed_bytes": total_bytes,
            "zero_secret_audit": usb_secret_audit,
        },
        component="usb_portable_exporter",
        summary=f"Packaged & verified MLLMCP + 3-Way Matrix DB + external directories for USB ({len(sha_files)} files, 0 secrets)",
    )

    return {
        "local_usb_stage": str(LOCAL_USB_STAGE),
        "tar_gz_archive": str(tar_local),
        "tar_gz_size_mb": round(tar_local.stat().st_size / (1024 * 1024), 2),
        "tar_gz_sha256": tar_sha256,
        "drive_usb_mirrors": mirrored_locations,
        "flashed_physical_usb_mounts": flashed_physical_usb,
        "section_file_counts": counts,
        "total_files": len(sha_files),
        "zero_secret_clean": usb_secret_audit["clean"],
    }


if __name__ == "__main__":
    print(json.dumps(build_usb_package(), indent=2))
