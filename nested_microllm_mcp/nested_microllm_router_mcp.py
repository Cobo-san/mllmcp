#!/usr/bin/env python3
"""Nested Micro-LLM MCP Router & Synaptic Kernel Relay (Crostini / Cloud Orchestrator).

Implements the Nested Mixture-of-Small-Experts MCP architecture across the 4-node Tailscale mesh:
  1. Moto G Play XT2271DL  -> Edge MCP Node 1 (`phone_mcp.py` on :8000/mcp)
  2. Motorola XT2615-1     -> Edge MCP Node 2 (`phone_mcp.py` on :8000/mcp + `microllm_mcp.py` on :8010/mcp)
  3. Chromebook (Crostini) -> Nested MCP Router (`nested_microllm_router_mcp.py` on :8020/mcp + Chrome DOM Bridge)
  4. Cloud VM / Colab      -> Synaptic 3-Way Matrix Storage (DuckDB / SQLite WAL / `.dat` ledger)

Key token-minimization design:
  - Calls `microllm_mcp.route_intent` FIRST so sub-1B models never see schemas from all 4 MCP servers at once.
  - Dispatches ONLY to the selected downstream MCP node (`phone_hw`, `chrome_dom`, or `kernel_log`).
  - Logs telemetry into the Synaptic 3-Way Matrix when available.
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any

from fastmcp import Client, FastMCP

mcp = FastMCP("Nested-MicroLLM-Synaptic-Router")

NODE_ENDPOINTS: dict[str, str] = {
    "xt2271dl": os.environ.get("XT2271DL_MCP_URL", "http://127.0.0.1:8000/mcp"),
    "xt2615_1": os.environ.get("XT2615_MCP_URL", "http://127.0.0.1:8001/mcp"),
    "microllm": os.environ.get("MICROLLM_MCP_URL", "http://127.0.0.1:8010/mcp"),
    "chrome_dom": os.environ.get("CHROME_BRIDGE_MCP_URL", "http://127.0.0.1:8030/mcp"),
}


def _extract_tool_text(call_res: Any) -> str:
    if hasattr(call_res, "data") and call_res.data is not None:
        return str(call_res.data)
    if hasattr(call_res, "content") and call_res.content:
        first = call_res.content[0]
        if hasattr(first, "text"):
            return str(first.text)
    return str(call_res)


async def _call_remote_tool(endpoint_url: str, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    try:
        async with Client(endpoint_url) as client:
            res = await client.call_tool(tool_name, arguments)
            raw = _extract_tool_text(res)
            try:
                return {"ok": True, "endpoint": endpoint_url, "tool": tool_name, "data": json.loads(raw)}
            except Exception:
                return {"ok": True, "endpoint": endpoint_url, "tool": tool_name, "data": raw}
    except Exception as exc:
        return {"ok": False, "endpoint": endpoint_url, "tool": tool_name, "error": str(exc)}


@mcp.tool()
async def list_mesh_topology() -> str:
    """Return configured Tailscale / local MCP endpoints and probe live tool counts."""
    report: dict[str, Any] = {}
    for node, url in NODE_ENDPOINTS.items():
        try:
            async with Client(url) as client:
                tools = await client.list_tools()
                report[node] = {
                    "url": url,
                    "reachable": True,
                    "tool_count": len(tools),
                    "tools": [t.name for t in tools],
                }
        except Exception as exc:
            report[node] = {"url": url, "reachable": False, "error": str(exc)}
    return json.dumps(report, indent=2)


@mcp.tool()
async def nested_dispatch(user_text: str, preferred_phone: str = "xt2271dl") -> str:
    """Route a user command via the Micro-LLM MCP worker, then invoke only the target node's MCP tool."""
    # Step 1: Query Micro-LLM expert MCP for flat intent classification
    route_call = await _call_remote_tool(
        NODE_ENDPOINTS["microllm"],
        "route_intent",
        {"user_text": user_text},
    )
    if route_call["ok"] and isinstance(route_call["data"], dict):
        route_obj = route_call["data"]
    else:
        low = user_text.lower()
        target = "phone_hw" if "battery" in low or "phone" in low else ("chrome_dom" if "chrome" in low else "kernel_log")
        route_obj = {"target": target, "confidence": 0.75, "backend": "router_local_fallback"}

    target = route_obj.get("target", "unknown")
    phone_url = NODE_ENDPOINTS.get(preferred_phone, NODE_ENDPOINTS["xt2271dl"])

    # Step 2: Dispatch strictly to the selected node (zero cross-node schema bloat)
    downstream: dict[str, Any]
    if target == "phone_hw":
        low = user_text.lower()
        if "wifi" in low:
            downstream = await _call_remote_tool(phone_url, "get_wifi_info", {})
        elif "clipboard" in low:
            downstream = await _call_remote_tool(phone_url, "read_clipboard", {})
        else:
            downstream = await _call_remote_tool(phone_url, "get_battery_status", {})
    elif target == "chrome_dom":
        downstream = await _call_remote_tool(NODE_ENDPOINTS["chrome_dom"], "get_active_tab", {})
    elif target == "kernel_log":
        sqlite_path = Path("/content/3way_matrix_local/metadata/matrix_metadata.sqlite")
        dat_idx_path = Path("/content/logs/synaptic_save_ledger.idx.json")
        latest_indexed_seq = None
        if dat_idx_path.exists():
            try:
                latest_indexed_seq = json.loads(dat_idx_path.read_text(encoding="utf-8")).get("latest_seq")
            except Exception:
                latest_indexed_seq = None
        downstream = {
            "ok": True,
            "tool": "synaptic_kernel_status",
            "matrix_sqlite_exists": sqlite_path.exists(),
            "dat_ledger_exists": Path("/content/logs/synaptic_save_ledger.dat").exists(),
            "dat_offset_index_exists": dat_idx_path.exists(),
            "latest_indexed_seq": latest_indexed_seq,
        }
    else:
        downstream = {"ok": False, "note": "Unclassified intent; no downstream MCP invoked."}

    # O(1) indexed telemetry append when fast_append_indexer is available & NESTED_ROUTER_LOG_APPENDS=1
    if os.environ.get("NESTED_ROUTER_LOG_APPENDS", "0") == "1":
        try:
            from fast_append_indexer import fast_append_event

            fast_append_event(
                event_type="nested_mcp_dispatch",
                component="nested_microllm_router_mcp",
                summary=f"Routed '{user_text[:60]}' -> {target}",
                metadata={"target": target, "confidence": route_obj.get("confidence")},
            )
        except Exception:
            pass

    return json.dumps(
        {
            "query": user_text,
            "microllm_route": route_obj,
            "downstream_execution": downstream,
        },
        indent=2,
    )


@mcp.tool()
async def relay_condensed_alert(raw_alert: str, target_phone: str = "xt2271dl", title: str = "Synaptic Alert") -> str:
    """Condense a verbose build/kernel alert via MicroLLM MCP (<=10 words) and push notification to phone MCP."""
    condensed = await _call_remote_tool(
        NODE_ENDPOINTS["microllm"],
        "condense_notification",
        {"raw_text": raw_alert},
    )
    summary = raw_alert[:80]
    if condensed["ok"] and isinstance(condensed["data"], dict):
        summary = str(condensed["data"].get("summary", summary))

    phone_url = NODE_ENDPOINTS.get(target_phone, NODE_ENDPOINTS["xt2271dl"])
    notify_res = await _call_remote_tool(
        phone_url,
        "send_notification",
        {"title": title, "content": summary},
    )
    return json.dumps({"summary": summary, "condense_step": condensed, "notify_step": notify_res}, indent=2)


@mcp.tool()
async def nested_batch_dispatch(commands_json: str, preferred_phone: str = "xt2271dl") -> str:
    """High-throughput concurrent batch router: dispatches a JSON array of commands in parallel via asyncio.gather."""
    try:
        commands = json.loads(commands_json)
        if not isinstance(commands, list):
            commands = [str(commands)]
    except Exception:
        commands = [ln.strip() for ln in commands_json.splitlines() if ln.strip()]

    async def _one(cmd_str: str) -> dict[str, Any]:
        raw = await nested_dispatch.fn(user_text=str(cmd_str), preferred_phone=preferred_phone) if hasattr(nested_dispatch, "fn") else await nested_dispatch(user_text=str(cmd_str), preferred_phone=preferred_phone)
        return json.loads(raw)

    results = await asyncio.gather(*[_one(str(c)) for c in commands])
    return json.dumps({"batch_count": len(results), "results": results}, indent=2)


@mcp.tool()
async def log_and_index_checkpoint(summary: str, component: str = "nested_mesh_router") -> str:
    """Append an O(1) hash-chained `.dat` event and refresh byte-offset + SQLite B-Tree indexes across systems."""
    try:
        import sys
        here = str(Path(__file__).resolve().parent)
        if here not in sys.path:
            sys.path.insert(0, here)
        from fast_append_indexer import fast_append_event

        rec = fast_append_event(
            event_type="mcp_indexed_checkpoint",
            component=component,
            summary=summary,
        )
        return json.dumps({"ok": True, "indexed_append": rec}, indent=2)
    except Exception as exc:
        return json.dumps({"ok": False, "error": str(exc)}, indent=2)


def main() -> None:
    transport: Any = os.environ.get("MCP_TRANSPORT", "http")
    host = os.environ.get("MCP_HOST", "0.0.0.0")
    port = int(os.environ.get("MCP_PORT", "8020"))
    mcp.run(transport=transport, host=host, port=port)


if __name__ == "__main__":
    main()
