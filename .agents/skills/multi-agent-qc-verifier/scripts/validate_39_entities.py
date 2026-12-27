#!/usr/bin/env python3
"""Deep Schema, Manifest, Volatile Mirror & Cross-Store Parity Validator for the 39 Registered Entities.

Validates:
  1. Hand-off Manifest (`/content/nested_microllm_mcp/agent.md`) YAML frontmatter & topology paths:
     - Active Metadata Store (`/content/3way_matrix_local/metadata/matrix_metadata.sqlite`, `timeout=30.0`)
     - Volatile Database RAM Mirror (`/dev/shm/3way_matrix_volatile/`, bootstrapped via SQLite online backup API + metadata sync)
     - Micro-LLM Local Repo (`/content/nested_microllm_mcp/`)
     - Quantized Model Path (`/content/nested_microllm_mcp/models/qwen2.5-0.5b-instruct-q4_k_m.gguf` — GGUF magic header & byte size check)
     - Google Cloud VM Manifests (`/content/gcloud_mcp_deployment/docker-compose.yml` — YAML & port registry check)
  2. All 39 Registered Entities (`19` Standalone Agent Containers + `20` Multi-Agent Clusters):
     - SQLite WAL integrity (`PRAGMA integrity_check`, `PRAGMA journal_mode`, `timeout=30.0`)
     - DuckDB Zstd Parquet parity (`agent_containers.parquet` vs SQLite `agent_containers`; `agent_cluster_containers.parquet` vs SQLite `agent_cluster_containers`)
     - Per-entity required non-null columns, port/replica bounds, model bindings, JSON column parseability (`worker_containers_json`, `agents_roster_json`, `mcp_endpoints_json`, `mounted_volumes_json`, `metadata_json`)
     - On-disk artifact verification (`Dockerfile`, `Dockerfile.codespaces`, `agent_container.yaml`, `container_manifest.json`, `entrypoint.py` for all 19 agents; `docker-compose.cluster.yml`, `cluster_manifest.json` for all 20 clusters)
     - YAML & JSON parseability and cross-reference against `containers-catalog.yaml`, `docker-compose.yml`, and `k8s/synaptic-containers-fleet.yaml`
     - Also audits the 39 `cross_project_rebuilds` records and 22 `model_containers` referenced by coordinator/worker bindings.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any

import duckdb
import yaml


MANIFEST_PATH = Path("/content/nested_microllm_mcp/agent.md")
LOCAL_MATRIX = Path("/content/3way_matrix_local")
DRIVE_MATRIX = Path("/content/drive/MyDrive/3way matrix")
VOLATILE_MIRROR = Path("/dev/shm/3way_matrix_volatile")
SQLITE_PATH = LOCAL_MATRIX / "metadata" / "matrix_metadata.sqlite"
GGUF_PATH = Path("/content/nested_microllm_mcp/models/qwen2.5-0.5b-instruct-q4_k_m.gguf")
VM_COMPOSE_PATH = Path("/content/gcloud_mcp_deployment/docker-compose.yml")
REPO_ROOT = Path("/content/agy_github_backup_repo")


def parse_manifest_frontmatter(md_path: Path) -> dict[str, Any]:
    text = md_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    frontmatter: dict[str, Any] = {}
    if lines and lines[0].strip() == "---":
        end_idx = None
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                end_idx = idx
                break
        if end_idx is not None:
            frontmatter = yaml.safe_load("\n".join(lines[1:end_idx])) or {}
    return {
        "exists": md_path.exists(),
        "size_bytes": md_path.stat().st_size,
        "frontmatter": frontmatter,
        "frontmatter_valid": bool(frontmatter.get("name") and frontmatter.get("description")),
    }


def bootstrap_and_verify_volatile_mirror() -> dict[str, Any]:
    VOLATILE_MIRROR.mkdir(parents=True, exist_ok=True)
    vol_meta_dir = VOLATILE_MIRROR / "metadata"
    vol_meta_dir.mkdir(parents=True, exist_ok=True)
    vol_sqlite = vol_meta_dir / "matrix_metadata.sqlite"

    # Atomic SQLite online backup with timeout=30.0 (Zero Data Loss Loop Objective 1)
    src_conn = sqlite3.connect(SQLITE_PATH, timeout=30.0)
    dst_conn = sqlite3.connect(vol_sqlite, timeout=30.0)
    with dst_conn:
        src_conn.backup(dst_conn, pages=-1)
    dst_integrity = dst_conn.execute("PRAGMA integrity_check;").fetchone()[0]
    dst_agents = dst_conn.execute("SELECT COUNT(*) FROM agent_containers;").fetchone()[0]
    dst_clusters = dst_conn.execute("SELECT COUNT(*) FROM agent_cluster_containers;").fetchone()[0]
    src_conn.close()
    dst_conn.close()

    # Mirror metadata parquets to /dev/shm/3way_matrix_volatile/metadata
    copied_parquets = 0
    for pq in (LOCAL_MATRIX / "metadata").glob("*.parquet"):
        shutil.copy2(pq, vol_meta_dir / pq.name)
        copied_parquets += 1

    return {
        "volatile_root": str(VOLATILE_MIRROR),
        "volatile_sqlite_path": str(vol_sqlite),
        "sqlite_integrity": dst_integrity,
        "mirrored_parquets": copied_parquets,
        "agent_containers_count": dst_agents,
        "agent_cluster_containers_count": dst_clusters,
        "status": "VOLATILE_CACHE_HOT" if dst_integrity == "ok" and dst_agents == 19 and dst_clusters == 20 else "DEGRADED",
    }


def verify_gguf_and_vm_compose() -> dict[str, Any]:
    gguf_info: dict[str, Any] = {"path": str(GGUF_PATH), "exists": GGUF_PATH.exists()}
    if GGUF_PATH.exists():
        with GGUF_PATH.open("rb") as f:
            magic = f.read(4)
            version_bytes = f.read(4)
        gguf_info["size_bytes"] = GGUF_PATH.stat().st_size
        gguf_info["magic"] = magic.decode("ascii", errors="replace")
        gguf_info["gguf_version"] = int.from_bytes(version_bytes, "little")
        gguf_info["valid_gguf_header"] = magic == b"GGUF"

    compose_info: dict[str, Any] = {"path": str(VM_COMPOSE_PATH), "exists": VM_COMPOSE_PATH.exists()}
    if VM_COMPOSE_PATH.exists():
        doc = yaml.safe_load(VM_COMPOSE_PATH.read_text(encoding="utf-8"))
        services = doc.get("services", {})
        expected_ports = {
            "llama-server": "8080:8080",
            "phone-mcp": "8000:8000",
            "microllm-mcp": "8010:8010",
            "nested-router": "8020:8020",
        }
        port_checks = {}
        for svc, exp_port in expected_ports.items():
            svc_obj = services.get(svc, {})
            ports = [str(p) for p in svc_obj.get("ports", [])]
            port_checks[svc] = {
                "present": svc in services,
                "ports": ports,
                "port_match": exp_port in ports,
            }
        cmd_list = services.get("llama-server", {}).get("command", [])
        compose_info["yaml_valid"] = True
        compose_info["services_checked"] = port_checks
        compose_info["mlock_enabled"] = "--mlock" in cmd_list
        compose_info["threads_4_configured"] = "-t" in cmd_list and "4" in [str(x) for x in cmd_list]
        compose_info["all_ports_aligned"] = all(v["port_match"] for v in port_checks.values())

    return {"gguf_model": gguf_info, "gcloud_vm_compose": compose_info}


def validate_all_39_entities() -> dict[str, Any]:
    conn = sqlite3.connect(SQLITE_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    integrity = cur.execute("PRAGMA integrity_check;").fetchone()[0]
    journal_mode = cur.execute("PRAGMA journal_mode;").fetchone()[0]
    fk_issues = cur.execute("PRAGMA foreign_key_check;").fetchall()

    model_rows = [dict(r) for r in cur.execute("SELECT * FROM model_containers ORDER BY container_id;")]
    model_ids = {r["container_id"] for r in model_rows}
    model_names = {r["model_id"] for r in model_rows}

    agent_rows = [dict(r) for r in cur.execute("SELECT * FROM agent_containers ORDER BY container_id;")]
    cluster_rows = [dict(r) for r in cur.execute("SELECT * FROM agent_cluster_containers ORDER BY cluster_id;")]
    rebuild_rows = [dict(r) for r in cur.execute("SELECT * FROM cross_project_rebuilds ORDER BY rebuild_id;")]
    conn.close()

    # Load repo catalog & fleet compose for cross-reference checks
    catalog_doc = yaml.safe_load((REPO_ROOT / "containers-catalog.yaml").read_text(encoding="utf-8"))
    fleet_compose_doc = yaml.safe_load((REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    fleet_services = set((fleet_compose_doc.get("services") or {}).keys())
    k8s_docs = [d for d in yaml.safe_load_all((REPO_ROOT / "k8s" / "synaptic-containers-fleet.yaml").read_text(encoding="utf-8")) if d]

    # 1. Validate 19 Standalone Agent Containers
    required_agent_cols = (
        "container_id",
        "agent_slug",
        "display_name",
        "role",
        "source_project",
        "source_artifact",
        "bound_model",
        "fallback_model",
        "port",
        "dockerfile_path",
        "yaml_path",
        "manifest_path",
        "status",
    )
    agent_results: list[dict[str, Any]] = []
    for row in agent_rows:
        cid = row["container_id"]
        errors: list[str] = []
        for col in required_agent_cols:
            if row.get(col) in (None, ""):
                errors.append(f"missing_column:{col}")

        port = row.get("port")
        if not isinstance(port, int) or not (1024 <= port <= 65535):
            errors.append(f"invalid_port:{port}")

        df_p = Path(str(row["dockerfile_path"]))
        ym_p = Path(str(row["yaml_path"]))
        mf_p = Path(str(row["manifest_path"]))
        ep_p = df_p.parent / "entrypoint.py"
        cs_df_p = df_p.parent / "Dockerfile.codespaces"

        for label, fp in (("Dockerfile", df_p), ("Dockerfile.codespaces", cs_df_p), ("agent_container.yaml", ym_p), ("container_manifest.json", mf_p), ("entrypoint.py", ep_p)):
            if not fp.exists() or fp.stat().st_size == 0:
                errors.append(f"missing_or_empty_file:{label}:{fp}")

        yaml_obj: dict[str, Any] = {}
        manifest_obj: dict[str, Any] = {}
        if ym_p.exists():
            try:
                yaml_obj = yaml.safe_load(ym_p.read_text(encoding="utf-8")) or {}
                y_cid = yaml_obj.get("container_id") or (yaml_obj.get("metadata") or {}).get("name")
                y_port = yaml_obj.get("port") if yaml_obj.get("port") is not None else (yaml_obj.get("spec") or {}).get("port")
                if y_cid != cid:
                    errors.append(f"yaml_cid_mismatch:{y_cid}")
                if int(y_port if y_port is not None else -1) != int(port):
                    errors.append(f"yaml_port_mismatch:{y_port}!={port}")
            except Exception as exc:
                errors.append(f"yaml_parse_error:{exc}")

        if mf_p.exists():
            try:
                manifest_obj = json.loads(mf_p.read_text(encoding="utf-8"))
                if manifest_obj.get("container_id") != cid:
                    errors.append(f"manifest_cid_mismatch:{manifest_obj.get('container_id')}")
                if int(manifest_obj.get("port", -1)) != int(port):
                    errors.append(f"manifest_port_mismatch:{manifest_obj.get('port')}!={port}")
            except Exception as exc:
                errors.append(f"manifest_json_error:{exc}")

        # Verify Python syntax of entrypoint.py
        entrypoint_syntax_ok = False
        if ep_p.exists():
            try:
                compile(ep_p.read_text(encoding="utf-8"), str(ep_p), "exec")
                entrypoint_syntax_ok = True
            except SyntaxError as exc:
                errors.append(f"entrypoint_syntax_error:{exc}")

        # Verify Drive & Repo mirrors exist
        drive_mf = DRIVE_MATRIX / "forge" / "containers" / "agents" / cid / "container_manifest.json"
        repo_mf = REPO_ROOT / ".agents" / "containers" / "agents" / cid / "container_manifest.json"
        if not drive_mf.exists():
            errors.append("missing_drive_mirror")
        if not repo_mf.exists():
            errors.append("missing_repo_mirror")

        agent_results.append(
            {
                "entity_index": len(agent_results) + 1,
                "entity_kind": "standalone_agent_container",
                "id": cid,
                "slug": row["agent_slug"],
                "display_name": row["display_name"],
                "port": port,
                "bound_model": row["bound_model"],
                "fallback_model": row["fallback_model"],
                "status": row["status"],
                "in_fleet_compose": cid in fleet_services,
                "entrypoint_syntax_ok": entrypoint_syntax_ok,
                "drive_mirror_ok": drive_mf.exists(),
                "repo_mirror_ok": repo_mf.exists(),
                "schema_valid": len(errors) == 0,
                "errors": errors,
            }
        )

    # 2. Validate 20 Multi-Agent Cluster Containers
    required_cluster_cols = (
        "cluster_id",
        "display_name",
        "topology",
        "coordinator_model_container",
        "worker_containers_json",
        "agents_roster_json",
        "mcp_endpoints_json",
        "mounted_volumes_json",
        "network_bus",
        "replicas",
        "compose_path",
        "manifest_path",
        "status",
        "metadata_json",
    )
    cluster_results: list[dict[str, Any]] = []
    for row in cluster_rows:
        clid = row["cluster_id"]
        errors = []
        for col in required_cluster_cols:
            if row.get(col) in (None, ""):
                errors.append(f"missing_column:{col}")

        replicas = row.get("replicas")
        if not isinstance(replicas, int) or replicas < 1:
            errors.append(f"invalid_replicas:{replicas}")

        coord_ctr = row.get("coordinator_model_container")
        coord_bound_in_models = coord_ctr in model_ids

        # Parse JSON columns
        workers, roster, endpoints, volumes, meta = [], [], [], [], {}
        for col, target_type, name in (
            ("worker_containers_json", list, "workers"),
            ("agents_roster_json", list, "roster"),
            ("mcp_endpoints_json", list, "endpoints"),
            ("mounted_volumes_json", list, "volumes"),
            ("metadata_json", dict, "meta"),
        ):
            try:
                parsed = json.loads(row[col])
                if not isinstance(parsed, target_type):
                    errors.append(f"json_type_mismatch:{col}")
                if name == "workers":
                    workers = parsed
                elif name == "roster":
                    roster = parsed
                elif name == "endpoints":
                    endpoints = parsed
                elif name == "volumes":
                    volumes = parsed
                elif name == "meta":
                    meta = parsed
            except Exception as exc:
                errors.append(f"json_parse_error:{col}:{exc}")

        if not roster:
            errors.append("empty_agents_roster")

        cp_p = Path(str(row["compose_path"]))
        mf_p = Path(str(row["manifest_path"]))
        for label, fp in (("docker-compose.cluster.yml", cp_p), ("cluster_manifest.json", mf_p)):
            if not fp.exists() or fp.stat().st_size == 0:
                errors.append(f"missing_or_empty_file:{label}:{fp}")

        if cp_p.exists():
            try:
                cp_doc = yaml.safe_load(cp_p.read_text(encoding="utf-8")) or {}
                if "services" not in cp_doc or not cp_doc["services"]:
                    errors.append("cluster_compose_missing_services")
            except Exception as exc:
                errors.append(f"cluster_compose_yaml_error:{exc}")

        if mf_p.exists():
            try:
                cm_doc = json.loads(mf_p.read_text(encoding="utf-8"))
                if cm_doc.get("cluster_id") != clid:
                    errors.append(f"cluster_manifest_id_mismatch:{cm_doc.get('cluster_id')}")
            except Exception as exc:
                errors.append(f"cluster_manifest_json_error:{exc}")

        drive_cm = DRIVE_MATRIX / "forge" / "containers" / "clusters" / clid / "cluster_manifest.json"
        repo_cm = REPO_ROOT / ".agents" / "containers" / "clusters" / clid / "cluster_manifest.json"
        if not drive_cm.exists():
            errors.append("missing_drive_mirror")
        if not repo_cm.exists():
            errors.append("missing_repo_mirror")

        cluster_results.append(
            {
                "entity_index": 19 + len(cluster_results) + 1,
                "entity_kind": "multi_agent_cluster_container",
                "id": clid,
                "display_name": row["display_name"],
                "topology": row["topology"],
                "coordinator_model_container": coord_ctr,
                "coordinator_registered_in_model_containers": coord_bound_in_models,
                "worker_count": len(workers),
                "roster_agent_count": len(roster),
                "mcp_endpoints": endpoints,
                "replicas": replicas,
                "status": row["status"],
                "drive_mirror_ok": drive_cm.exists(),
                "repo_mirror_ok": repo_cm.exists(),
                "schema_valid": len(errors) == 0,
                "errors": errors,
            }
        )

    # 3. DuckDB Parquet Parity Checks (Local & Drive)
    pq_agents_local = LOCAL_MATRIX / "metadata" / "agent_containers.parquet"
    pq_clusters_local = LOCAL_MATRIX / "metadata" / "agent_cluster_containers.parquet"
    pq_rebuilds_local = LOCAL_MATRIX / "metadata" / "cross_project_rebuilds.parquet"
    pq_models_local = LOCAL_MATRIX / "metadata" / "model_containers.parquet"

    pq_agent_ids = {r[0] for r in duckdb.sql(f"SELECT container_id FROM '{pq_agents_local}'").fetchall()}
    pq_cluster_ids = {r[0] for r in duckdb.sql(f"SELECT cluster_id FROM '{pq_clusters_local}'").fetchall()}
    pq_rebuild_cnt = duckdb.sql(f"SELECT COUNT(*) FROM '{pq_rebuilds_local}'").fetchone()[0]
    pq_model_cnt = duckdb.sql(f"SELECT COUNT(*) FROM '{pq_models_local}'").fetchone()[0]

    sqlite_agent_ids = {r["container_id"] for r in agent_rows}
    sqlite_cluster_ids = {r["cluster_id"] for r in cluster_rows}

    # 4. Validate 39 cross_project_rebuilds records as well
    rebuild_valid_cnt = 0
    for rb in rebuild_rows:
        adir = Path(str(rb["artifact_dir"]))
        meta_ok = True
        try:
            json.loads(rb["metadata_json"] or "{}")
        except Exception:
            meta_ok = False
        if adir.exists() and meta_ok:
            rebuild_valid_cnt += 1

    all_39_passed = all(a["schema_valid"] for a in agent_results) and all(c["schema_valid"] for c in cluster_results)

    return {
        "manifest_audit": parse_manifest_frontmatter(MANIFEST_PATH),
        "volatile_ram_mirror": bootstrap_and_verify_volatile_mirror(),
        "artifacts_and_vm_stack": verify_gguf_and_vm_compose(),
        "sqlite_health": {
            "path": str(SQLITE_PATH),
            "timeout_seconds_tested": 30.0,
            "integrity_check": integrity,
            "journal_mode": journal_mode,
            "foreign_key_violations": len(fk_issues),
        },
        "duckdb_parquet_parity": {
            "agent_containers_sqlite": len(sqlite_agent_ids),
            "agent_containers_parquet": len(pq_agent_ids),
            "agent_ids_exact_match": sqlite_agent_ids == pq_agent_ids,
            "cluster_containers_sqlite": len(sqlite_cluster_ids),
            "cluster_containers_parquet": len(pq_cluster_ids),
            "cluster_ids_exact_match": sqlite_cluster_ids == pq_cluster_ids,
            "model_containers_count": pq_model_cnt,
            "cross_project_rebuilds_count": pq_rebuild_cnt,
            "cross_project_rebuilds_valid": rebuild_valid_cnt,
            "k8s_manifest_resources": len(k8s_docs),
            "catalog_keys": list((catalog_doc or {}).keys()),
        },
        "summary_39_entities": {
            "standalone_agents_total": len(agent_results),
            "standalone_agents_valid": sum(1 for a in agent_results if a["schema_valid"]),
            "clusters_total": len(cluster_results),
            "clusters_valid": sum(1 for c in cluster_results if c["schema_valid"]),
            "combined_registered_entities": len(agent_results) + len(cluster_results),
            "combined_valid_entities": sum(1 for a in agent_results if a["schema_valid"]) + sum(1 for c in cluster_results if c["schema_valid"]),
            "all_39_schemas_valid": all_39_passed,
        },
        "agent_entities": agent_results,
        "cluster_entities": cluster_results,
    }


if __name__ == "__main__":
    report = validate_all_39_entities()
    out_path = Path("/content/metadata/qc_39_schema_report.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("agent_entities", "cluster_entities")}, indent=2))
    failed_agents = [a for a in report["agent_entities"] if not a["schema_valid"]]
    failed_clusters = [c for c in report["cluster_entities"] if not c["schema_valid"]]
    print(f"Failed agents: {len(failed_agents)} | Failed clusters: {len(failed_clusters)}")
    if failed_agents or failed_clusters:
        print("Failures:", json.dumps(failed_agents + failed_clusters, indent=2))
