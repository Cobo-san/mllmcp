#!/usr/bin/env python3
"""Convert tracked repository text and laptop inventory into a local raw/vector corpus."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

import numpy as np
from markitdown import MarkItDown
from sklearn.feature_extraction.text import HashingVectorizer


SKIP_PARTS = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "node_modules",
}
SKIP_NAME_RE = re.compile(
    r"(?i)(^\.env($|\.)|credential|secret|private[_-]?key|id_rsa|"
    r"(^|[_-])(access|refresh|oauth)[_-]?token($|[_-]))"
)
SECRET_RE = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
    r"|(?:gh[pousr]_[A-Za-z0-9]{20,}|AIzaSy[A-Za-z0-9_-]{30,})"
    r"|(?i:(?:api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret)"
    r"\s*[:=]\s*['\"]?[A-Za-z0-9_./+=-]{24,})"
)
TEXT_EXTENSIONS = {
    ".c",
    ".cfg",
    ".conf",
    ".cpp",
    ".codespaces",
    ".css",
    ".dat",
    ".go",
    ".h",
    ".html",
    ".ini",
    ".java",
    ".js",
    ".json",
    ".md",
    ".mjs",
    ".py",
    ".rst",
    ".sh",
    ".sql",
    ".svg",
    ".toml",
    ".ts",
    ".tsx",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}
MARKITDOWN_EXTENSIONS = {".csv", ".html", ".xml"}
FENCE_LANGUAGES = {
    ".json": "json",
    ".py": "python",
    ".sh": "bash",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".xml": "xml",
    ".html": "html",
    ".css": "css",
    ".js": "javascript",
    ".mjs": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".sql": "sql",
    ".go": "go",
    ".java": "java",
    ".c": "c",
    ".cpp": "cpp",
}
VECTOR_SPACE = "local_hashed_semantic_384d"
VECTOR_DIM = 384


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tracked_repo_files(repo_root: Path) -> list[Path]:
    result = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "-z"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return [repo_root / p for p in result.stdout.decode("utf-8").split("\0") if p]


def is_sensitive_path(path: Path) -> bool:
    return any(part in SKIP_PARTS or SKIP_NAME_RE.search(part) for part in path.parts)


def snapshot_files(snapshot_root: Path) -> list[Path]:
    names = (
        "00_hardware_os.json",
        "01_packages/apt_packages.json",
        "01_packages/snap_packages.json",
        "rebuild_order.json",
        "metadata.json",
    )
    return [snapshot_root / name for name in names if (snapshot_root / name).is_file()]


def notebook_to_markdown(path: Path, raw: bytes) -> str:
    notebook = json.loads(raw.decode("utf-8"))
    sections: list[str] = [f"# Notebook: {path.name}"]
    for cell in notebook.get("cells", []):
        source = cell.get("source", "")
        text = "".join(source) if isinstance(source, list) else str(source)
        if not text.strip():
            continue
        if cell.get("cell_type") == "markdown":
            sections.append(text.rstrip())
        elif cell.get("cell_type") == "code":
            sections.append(f"```python\n{text.rstrip()}\n```")
    return "\n\n".join(sections) + "\n"


def convert_file(path: Path, repo_root: Path, markitdown: MarkItDown) -> tuple[str, str]:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"not UTF-8 text: {exc}") from exc

    relative = path.relative_to(repo_root).as_posix()
    if path.suffix.lower() == ".ipynb":
        return notebook_to_markdown(path, raw), "notebook-source-only"
    if path.suffix.lower() in MARKITDOWN_EXTENSIONS:
        result = markitdown.convert_local(str(path))
        converted = result.markdown.strip()
        if not converted:
            raise ValueError("MarkItDown returned empty Markdown")
        return converted + "\n", "markitdown-local"

    if path.suffix.lower() in {".json", ".yaml", ".yml", ".toml"}:
        try:
            parsed: Any
            if path.suffix.lower() == ".json":
                parsed = json.loads(text)
                text = json.dumps(parsed, indent=2, ensure_ascii=False)
            else:
                import yaml

                parsed = yaml.safe_load(text)
                if parsed is not None:
                    text = yaml.safe_dump(parsed, sort_keys=False, allow_unicode=True)
        except Exception:
            pass

    language = FENCE_LANGUAGES.get(path.suffix.lower(), "")
    if language:
        return f"# {relative}\n\n```{language}\n{text.rstrip()}\n```\n", "local-text-fenced"
    return f"# {relative}\n\n{text.rstrip()}\n", "local-text"


def build_corpus(repo_root: Path, snapshot_root: Path, output_root: Path) -> dict[str, Any]:
    repo_root = repo_root.resolve()
    snapshot_root = snapshot_root.resolve()
    output_root = output_root.resolve()
    if output_root.exists():
        raise FileExistsError(f"Output already exists; choose a fresh path: {output_root}")

    inputs: list[tuple[str, Path]] = [
        ("repository", path) for path in tracked_repo_files(repo_root)
    ]
    inputs.extend(("laptop_snapshot", path) for path in snapshot_files(snapshot_root))

    created_at = utc_now()
    snapshot_id = "local-rebuild-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    vectorizer = HashingVectorizer(
        n_features=VECTOR_DIM,
        alternate_sign=True,
        norm="l2",
        ngram_range=(1, 2),
    )
    markitdown = MarkItDown(enable_plugins=False)

    raw_root = output_root / "raw"
    converted_root = output_root / "converted"
    entries: list[dict[str, Any]] = []
    ledger: list[dict[str, Any]] = []
    vector_texts: list[str] = []
    chunk_uids: list[str] = []
    skipped: list[dict[str, str]] = []

    for source_group, path in inputs:
        relative = path.relative_to(repo_root).as_posix() if source_group == "repository" else (
            Path("laptop_compilation_tree") / path.relative_to(snapshot_root)
        ).as_posix()
        if is_sensitive_path(Path(relative)):
            skipped.append({"path": relative, "reason": "sensitive_or_generated_path"})
            continue
        if path.suffix.lower() == ".parquet":
            skipped.append({"path": relative, "reason": "binary_parquet"})
            continue
        if path.suffix and path.suffix.lower() not in TEXT_EXTENSIONS and path.suffix.lower() != ".ipynb":
            skipped.append({"path": relative, "reason": "unsupported_file_type"})
            continue

        try:
            source_bytes = path.read_bytes()
            source_text = source_bytes.decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            skipped.append({"path": relative, "reason": f"unreadable_or_binary:{type(exc).__name__}"})
            continue
        if SECRET_RE.search(source_text):
            skipped.append({"path": relative, "reason": "possible_secret_in_source"})
            continue

        try:
            converted, converter = convert_file(path, repo_root, markitdown)
        except Exception as exc:
            skipped.append({"path": relative, "reason": f"conversion_failed:{type(exc).__name__}:{exc}"})
            continue
        converted_bytes = converted.encode("utf-8")
        raw_sha = sha256(converted_bytes)
        source_sha = sha256(source_bytes)
        asset_id = sha256(f"{source_group}:{relative}".encode("utf-8"))
        chunk_uid = sha256(f"{asset_id}:{raw_sha}".encode("utf-8"))
        raw_rel = Path("raw") / "blobs" / raw_sha[:2] / f"{raw_sha}.md"
        converted_rel = Path("converted") / f"{asset_id}.md"
        raw_path = output_root / raw_rel
        converted_path = output_root / converted_rel
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        converted_path.parent.mkdir(parents=True, exist_ok=True)
        if not raw_path.exists():
            raw_path.write_bytes(converted_bytes)
        converted_path.write_bytes(converted_bytes)

        entry = {
            "asset_id": asset_id,
            "chunk_uid": chunk_uid,
            "snapshot_id": snapshot_id,
            "source_group": source_group,
            "source_path": relative,
            "source_sha256": source_sha,
            "source_size_bytes": len(source_bytes),
            "converter": converter,
            "captured_at_utc": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z"),
            "ingested_at_utc": created_at,
            "raw": {
                "blob_path": raw_rel.as_posix(),
                "sha256": raw_sha,
                "size_bytes": len(converted_bytes),
            },
            "converted_markdown_path": converted_rel.as_posix(),
            "vector": {
                "space_id": VECTOR_SPACE,
                "row": len(chunk_uids),
                "dimension": VECTOR_DIM,
                "status": "local_fallback",
                "pending_model_spaces": ["local_minilm_l6_v2_384d", "gemini_embedding_2_768d"],
            },
        }
        entries.append(entry)
        chunk_uids.append(chunk_uid)
        vector_texts.append(f"title: {path.name} | text: {converted[:3000]}")
        ledger.append({
            "snapshot_id": snapshot_id,
            "timestamp": created_at,
            "op": "APPEND",
            "chunk_uid": chunk_uid,
            "asset_id": asset_id,
            "rel_path": relative,
            "sha256": raw_sha,
            "raw_blob_path": raw_rel.as_posix(),
            "raw_text": converted,
        })

    if not entries:
        raise RuntimeError("No files were converted; refusing to emit an empty corpus")

    matrix = vectorizer.transform(vector_texts).toarray().astype(np.float32)
    vectors_dir = output_root / "vectors" / VECTOR_SPACE
    vectors_dir.mkdir(parents=True, exist_ok=True)
    np.save(vectors_dir / "embeddings.npy", matrix, allow_pickle=False)
    (vectors_dir / "chunk_uids.json").write_text(
        json.dumps(chunk_uids, indent=2) + "\n", encoding="utf-8"
    )
    (vectors_dir / "index.json").write_text(
        json.dumps(
            [
                {
                    "row": entry["vector"]["row"],
                    "chunk_uid": entry["chunk_uid"],
                    "asset_id": entry["asset_id"],
                    "source_path": entry["source_path"],
                    "raw_sha256": entry["raw"]["sha256"],
                }
                for entry in entries
            ],
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (vectors_dir / "manifest.json").write_text(
        json.dumps(
            {
                "snapshot_id": snapshot_id,
                "space_id": VECTOR_SPACE,
                "backend": "sklearn.feature_extraction.text.HashingVectorizer",
                "dimensionality": VECTOR_DIM,
                "normalized": True,
                "vector_count": len(entries),
                "model_embeddings_status": "pending",
                "generated_at_utc": created_at,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (raw_root / "append_ledger.jsonl").write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in ledger),
        encoding="utf-8",
    )

    manifest = {
        "schema_version": 1,
        "snapshot_id": snapshot_id,
        "created_at_utc": created_at,
        "sources": {
            "repository": str(repo_root),
            "laptop_snapshot": str(snapshot_root),
            "selection": "git-tracked UTF-8 text plus snapshot inventory JSON",
        },
        "planes": {
            "raw_ledger": "raw/append_ledger.jsonl",
            "raw_blobs_root": "raw/blobs",
            "converted_root": "converted",
            "vector_space": VECTOR_SPACE,
            "embeddings": f"vectors/{VECTOR_SPACE}/embeddings.npy",
            "vector_index": f"vectors/{VECTOR_SPACE}/index.json",
            "metadata_index": "metadata.json",
        },
        "vector_model_status": "pending",
        "matrix_ingest_status": "pending_matrix_hydration",
        "converted_count": len(entries),
        "skipped_count": len(skipped),
        "files": entries,
        "skipped": skipped,
    }
    output_root.mkdir(parents=True, exist_ok=True)
    (output_root / "metadata.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (output_root / "rebuild_order.json").write_text(
        json.dumps(
            {
                "snapshot_id": snapshot_id,
                "order": [
                    "metadata.json",
                    "raw/append_ledger.jsonl",
                    "raw/blobs/",
                    "converted/",
                    f"vectors/{VECTOR_SPACE}/manifest.json",
                    f"vectors/{VECTOR_SPACE}/embeddings.npy",
                    "matrix_ingest_after_hydration",
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return {
        "snapshot_id": snapshot_id,
        "output_root": str(output_root),
        "converted_count": len(entries),
        "skipped_count": len(skipped),
        "vector_shape": list(matrix.shape),
        "vector_space": VECTOR_SPACE,
        "matrix_ingest_status": "pending_matrix_hydration",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--snapshot-root", type=Path, default=Path("laptop_compilation_tree"))
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("laptop_compilation_tree/reintegration"),
    )
    args = parser.parse_args()
    try:
        report = build_corpus(args.repo_root, args.snapshot_root, args.output_root)
    except Exception as exc:
        print(f"Local rebuild ingestion failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
