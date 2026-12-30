"""Persist telemetry records associated with hyperlinks."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
from urllib.parse import urlsplit
from typing import Any


def hyper_link(
    hyperlink: str,
    telemetry: dict[str, Any],
    embedding: list[float] | None = None,
    source: str | None = None,
) -> dict[str, Any]:
    """Append telemetry and optional embedding data linked to an HTTP(S) URL."""
    if not isinstance(hyperlink, str):
        raise ValueError("hyperlink must be a string")
    normalized_url = hyperlink.strip()
    parsed = urlsplit(normalized_url)
    if (
        parsed.scheme.lower() not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError("hyperlink must be an HTTP(S) URL without embedded credentials")
    try:
        parsed.port
    except ValueError as exc:
        raise ValueError(f"hyperlink has an invalid port: {exc}") from exc
    if not isinstance(telemetry, dict):
        raise ValueError("telemetry must be a JSON object")
    if embedding is not None and (
        not isinstance(embedding, list)
        or any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for value in embedding
        )
    ):
        raise ValueError("embedding must be a list of finite numbers")
    if source is not None and not isinstance(source, str):
        raise ValueError("source must be a string when provided")

    record: dict[str, Any] = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "hyperlink": normalized_url,
        "telemetry": telemetry,
        "embedding": embedding,
        "source": source,
    }
    canonical_record = json.dumps(
        record, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    record["record_id"] = hashlib.sha256(canonical_record.encode("utf-8")).hexdigest()
    line = json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n"

    path = Path(
        os.environ.get(
            "HYPER_LINK_TELEMETRY_PATH",
            "~/.local/state/mllmcp/hyper-link-telemetry.jsonl",
        )
    ).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as output:
        output.write(line)
        output.flush()

    return {
        "status": "persisted",
        "record_id": record["record_id"],
        "path": str(path),
    }
