#!/usr/bin/env python3
"""Zero-data-loss audit: every source file must exist in the USB stage (by size, or inside blobs/binaries archives)."""
import json, os, tarfile, hashlib
from pathlib import Path

STAGE = Path("/content/usb_portable_export_mllmcp")
D = Path("/content/drive/MyDrive")
PAIRS = [
    (Path("/content/3way_matrix_local"), STAGE / "02_database_3way_matrix"),
    (Path("/content/agy_github_backup_repo"), STAGE / "03_repo_and_containers/agy_github_backup_repo"),
    (Path("/content/nested_microllm_mcp"), STAGE / "04_engine_and_nested_microllm/nested_microllm_mcp"),
    (Path("/content/.agents"), STAGE / "04_engine_and_nested_microllm/.agents"),
    (Path("/content/memory"), STAGE / "04_engine_and_nested_microllm/memory"),
    (Path("/content/metadata"), STAGE / "04_engine_and_nested_microllm/metadata"),
    (Path("/content/logs"), STAGE / "04_engine_and_nested_microllm/logs"),
    (D / "QENTA-PRIME Project Sources", STAGE / "05_external_drive_directories/QENTA-PRIME_Project_Sources"),
    (D / "HyperV_Architect", STAGE / "05_external_drive_directories/HyperV_Architect"),
    (D / "tunnel-agent", STAGE / "05_external_drive_directories/tunnel-agent"),
    (D / "under the bridge", STAGE / "05_external_drive_directories/under_the_bridge"),
    (D / "cobo-san build documents/04_System_Manifests_and_Blueprints", STAGE / "05_external_drive_directories/cobo-san_04_System_Manifests_and_Blueprints"),
    (D / "ServerConfigExport_LOCUTUS_20260618_005816", STAGE / "05_external_drive_directories/ServerConfigExport_LOCUTUS_configs"),
    (D / "Antigravity_Gemini_Cloud_Vault/living_repository/cobo-san", STAGE / "05_external_drive_directories/living_repository_cobo_san"),
    (D / "synaptic vault bridge", STAGE / "05_external_drive_directories/synaptic_vault_bridge"),
]
# Intentional, non-data exclusions (regenerable / recursive / cloud-native stubs)
SKIP_SUFFIX = ("-wal", "-shm", ".pyc")  # SQLite WAL is checkpointed into .sqlite before copy
SKIP_DIRS = {"__pycache__", "node_modules", "USB_PORTABLE_EXPORT_MLLMCP", ".git"}

blob_names = set()
bt = STAGE / "02_database_3way_matrix/raw/blobs_all.tar.gz"
if bt.exists():
    with tarfile.open(bt) as tf:
        blob_names = {m.name for m in tf.getmembers() if m.isfile()}
drivers_root = STAGE / "07_full_binaries/LOCUTUS_Drivers"

missing, gdoc_stubs, checked = [], [], 0
for src, dst in PAIRS:
    if not src.exists():
        continue
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in files:
            if fn.endswith(SKIP_SUFFIX):
                continue
            sp = Path(root) / fn
            rel = sp.relative_to(src)
            checked += 1
            if sp.suffix.lower() in {".gdoc", ".gsheet", ".gslides", ".gprj"}:
                gdoc_stubs.append(str(sp)); continue
            if rel.parts[:2] == ("raw", "blobs") and "/".join(rel.parts[1:]) in blob_names:
                continue
            if rel.parts and rel.parts[0] == "Drivers" and (drivers_root / Path(*rel.parts[1:])).exists():
                continue
            if fn == "MLLMCP_SYNAPTIC_3WAY_USB_VAULT.tar.gz":
                continue  # the package itself (recursive)
            dp = dst / rel
            try:
                if not dp.exists() or dp.stat().st_size != sp.stat().st_size:
                    missing.append(str(sp))
            except OSError:
                missing.append(str(sp))

report = {"checked_source_files": checked, "missing_count": len(missing), "missing": missing[:200],
          "google_native_stubs_cloud_only": len(gdoc_stubs), "gdoc_examples": gdoc_stubs[:20],
          "zero_data_loss": not missing}
Path("/content/metadata/zero_loss_audit.json").write_text(json.dumps(report, indent=2))
print(json.dumps({k: v for k, v in report.items() if k not in ("missing", "gdoc_examples")} | {"missing_sample": missing[:15], "gdoc_sample": gdoc_stubs[:5]}, indent=2))
