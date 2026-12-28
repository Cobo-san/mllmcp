#!/usr/bin/env python3
"""Micro-LLM FastMCP Worker Server backed by llama-server (llama.cpp).

Wraps a single resident sub-1B quantized GGUF model (e.g., qwen2.5-0.5b-instruct-q4_k_m.gguf)
on http://127.0.0.1:8080/v1/chat/completions into narrow, strict-JSON MCP expert tools:
  - route_intent: Classifies user command into target node (phone_hw, chrome_dom, kernel_log, unknown)
  - condense_notification: Compresses verbose alerts into <=10 words
  - draft_tool_args: Extracts minimal structured JSON tool arguments for downstream MCP execution
  - worker_health: Reports llama-server readiness and resident micro-LLM config

Includes a deterministic rule-based fallback when `MICROLLM_FALLBACK_RULES=1` (default)
if llama-server is warming up or unreachable, keeping tight-RAM edge nodes resilient.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from fastmcp import FastMCP
import httpx
from starlette.requests import Request
from starlette.responses import JSONResponse

mcp = FastMCP("MicroLLM-Workers")

LLAMA_URL = os.environ.get("LLAMA_URL", "http://127.0.0.1:8080/v1/chat/completions")
LLAMA_HEALTH_URL = os.environ.get("LLAMA_HEALTH_URL", "http://127.0.0.1:8080/health")
MODEL_ALIAS = os.environ.get("MICROLLM_MODEL", "qwen2.5-0.5b-instruct-q4_k_m.gguf")
TIMEOUT = float(os.environ.get("LLAMA_TIMEOUT", "4.0"))
FALLBACK_RULES = os.environ.get("MICROLLM_FALLBACK_RULES", "1") == "1"
USE_NEURAL_PROTOTYPE_FALLBACK = os.environ.get("MICROLLM_NEURAL_FALLBACK", "1") == "1"

# Persistent pooled HTTP client + cached neural router (zero TCP handshake or cold-load tax per request)
_SHARED_HTTP_CLIENT: httpx.AsyncClient | None = None
_NEURAL_ROUTER_SINGLETON: Any = None


def _get_http_client() -> httpx.AsyncClient:
    global _SHARED_HTTP_CLIENT
    if _SHARED_HTTP_CLIENT is None or _SHARED_HTTP_CLIENT.is_closed:
        _SHARED_HTTP_CLIENT = httpx.AsyncClient(
            timeout=TIMEOUT,
            limits=httpx.Limits(max_keepalive_connections=16, max_connections=32),
        )
    return _SHARED_HTTP_CLIENT


def _get_neural_router() -> Any:
    global _NEURAL_ROUTER_SINGLETON
    if _NEURAL_ROUTER_SINGLETON is not None:
        return _NEURAL_ROUTER_SINGLETON
    if not USE_NEURAL_PROTOTYPE_FALLBACK:
        return None
    try:
        import sys
        if "/content" not in sys.path:
            sys.path.insert(0, "/content")
        from synaptic_neural_mcp_optimizer import SynapticNeuralMCPClassifier, ZeroOverheadVectorCache
        from synaptic_matrix_brain import PersistentSynapticMatrix, VectorizationEngine
        mat = PersistentSynapticMatrix(local_root="/content/3way_matrix_local", drive_matrix_root=None)
        vec = VectorizationEngine(backend="local_minilm")
        _NEURAL_ROUTER_SINGLETON = SynapticNeuralMCPClassifier(ZeroOverheadVectorCache(mat, vec))
    except Exception:
        _NEURAL_ROUTER_SINGLETON = False
    return _NEURAL_ROUTER_SINGLETON or None


def _heuristic_route(user_text: str) -> dict[str, Any]:
    low = user_text.lower()
    if any(k in low for k in ("battery", "clipboard", "toast", "notify", "notification", "wifi", "speak", "tts", "phone", "handset", "motorola", "xt2271dl", "xt2615")):
        return {"target": "phone_hw", "confidence": 0.91, "backend": "deterministic_fallback"}
    if any(k in low for k in ("chrome", "browser", "tab", "dom", "click", "url", "page", "form", "website", "chromebook", "html")):
        return {"target": "chrome_dom", "confidence": 0.9, "backend": "deterministic_fallback"}
    if any(k in low for k in ("kernel", "duckdb", "sqlite", "matrix", "log", "ledger", "vector", "parquet", "neural", "healing", "container", "sft")):
        return {"target": "kernel_log", "confidence": 0.89, "backend": "deterministic_fallback"}
    return {"target": "unknown", "confidence": 0.5, "backend": "deterministic_fallback"}


def _smart_local_route(user_text: str) -> dict[str, Any]:
    nr = _get_neural_router()
    if nr is not None:
        return nr.classify_one(user_text)
    return _heuristic_route(user_text)


def _heuristic_condense(raw_text: str) -> dict[str, Any]:
    words = re.sub(r"\s+", " ", raw_text.strip()).split()
    summary = " ".join(words[:10])
    return {"summary": summary, "backend": "deterministic_fallback"}


async def _llama_json(system: str, prompt: str, max_tokens: int = 128) -> dict[str, Any]:
    payload = {
        "model": MODEL_ALIAS,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.1,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    try:
        client = _get_http_client()
        res = await client.post(LLAMA_URL, json=payload)
        res.raise_for_status()
        content = res.json()["choices"][0]["message"]["content"].strip()
        parsed = json.loads(content)
        if isinstance(parsed, dict):
            parsed.setdefault("backend", "llama-server")
            return parsed
        return {"result": parsed, "backend": "llama-server"}
    except Exception as exc:
        return {"error": str(exc)}


@mcp.tool()
async def route_intent(user_text: str) -> str:
    """Classify a command into target node and confidence. Returns strict JSON."""
    result = await _llama_json(
        system=(
            'Return ONLY valid JSON with keys "target" (one of: "phone_hw", "chrome_dom", '
            '"kernel_log", "unknown") and "confidence" (0.0 to 1.0).'
        ),
        prompt=user_text,
        max_tokens=64,
    )
    if "error" in result and FALLBACK_RULES:
        fallback = _smart_local_route(user_text)
        fallback["llama_note"] = result["error"]
        return json.dumps(fallback)
    return json.dumps(result)


@mcp.tool()
async def condense_notification(raw_text: str) -> str:
    """Compress a verbose alert into a 10-word summary. Returns strict JSON."""
    result = await _llama_json(
        system='Return ONLY valid JSON with key "summary" containing a string of 10 words or fewer.',
        prompt=raw_text,
        max_tokens=64,
    )
    if "error" in result and FALLBACK_RULES:
        fallback = _heuristic_condense(raw_text)
        fallback["llama_note"] = result["error"]
        return json.dumps(fallback)
    return json.dumps(result)


@mcp.tool()
async def draft_tool_args(user_text: str, tool_name: str, required_keys_csv: str = "") -> str:
    """Extract compact JSON arguments for a specific MCP tool without burning full schema context."""
    keys = [k.strip() for k in required_keys_csv.split(",") if k.strip()]
    result = await _llama_json(
        system=(
            f'Extract arguments for tool "{tool_name}". '
            f'Return ONLY valid JSON with keys {json.dumps(keys) if keys else "matching the command"}.'
        ),
        prompt=user_text,
        max_tokens=96,
    )
    if "error" in result and FALLBACK_RULES:
        args = {k: user_text for k in keys} if keys else {"text": user_text}
        return json.dumps({"tool": tool_name, "args": args, "backend": "deterministic_fallback"})
    return json.dumps(result)


@mcp.tool()
async def worker_health() -> str:
    """Check local llama-server (port 8080) status and resident micro-LLM configuration."""
    llama_ok = False
    detail = "unreachable"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(LLAMA_HEALTH_URL)
            llama_ok = r.status_code == 200
            detail = r.text[:200]
    except Exception as exc:
        detail = str(exc)
    return json.dumps(
        {
            "mcp_server": "MicroLLM-Workers",
            "llama_url": LLAMA_URL,
            "model": MODEL_ALIAS,
            "llama_server_online": llama_ok,
            "fallback_rules_enabled": FALLBACK_RULES,
            "detail": detail,
        }
    )


@mcp.custom_route("/health", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    health = json.loads(await worker_health())
    return JSONResponse({"status": "ok", **health})


def main() -> None:
    transport: Any = os.environ.get("MCP_TRANSPORT", "http")
    host = os.environ.get("MCP_HOST", "0.0.0.0")
    port = int(os.environ.get("MCP_PORT", "8010"))
    mcp.run(transport=transport, host=host, port=port)


if __name__ == "__main__":
    main()
