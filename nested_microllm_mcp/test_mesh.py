#!/usr/bin/env python3
"""Deterministic Mesh Verification Client for Phone MCP, Micro-LLM MCP & Nested Router.

Runs from ChromeOS (Crostini), primary phone (XT2615-1), or Colab/Cloud VM over Tailscale
without requiring an external cloud LLM.

Supports two modes:
  1. Remote Tailscale / HTTP mode (`python3 test_mesh.py`) using env vars or Tailscale URLs.
  2. Self-contained local smoke test (`python3 test_mesh.py --local-smoke`) that spins up
     `phone_mcp.py`, `microllm_mcp.py`, and `nested_microllm_router_mcp.py` locally and verifies
     nested MCP-to-MCP tool routing end-to-end.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

from fastmcp import Client


DEFAULT_EDGE_NODES = {
    "xt2271dl_phone": os.environ.get("XT2271DL_MCP_URL", "http://127.0.0.1:8000/mcp"),
    "microllm_worker": os.environ.get("MICROLLM_MCP_URL", "http://127.0.0.1:8010/mcp"),
    "nested_router": os.environ.get("NESTED_ROUTER_MCP_URL", "http://127.0.0.1:8020/mcp"),
}


def _unwrap(res: Any) -> str:
    if hasattr(res, "data") and res.data is not None:
        return str(res.data)
    if hasattr(res, "content") and res.content:
        c0 = res.content[0]
        if hasattr(c0, "text"):
            return str(c0.text)
    return str(res)


async def verify_mesh(endpoints: dict[str, str]) -> dict[str, Any]:
    summary: dict[str, Any] = {"nodes": {}, "nested_flow": {}}

    for name, url in endpoints.items():
        async with Client(url) as client:
            tools = await client.list_tools()
            tool_names = [t.name for t in tools]
            node_info: dict[str, Any] = {"url": url, "tool_count": len(tool_names), "tools": tool_names}
            if "get_battery_status" in tool_names:
                batt = await client.call_tool("get_battery_status", {})
                node_info["sample_battery"] = _unwrap(batt)
            if "route_intent" in tool_names:
                ri = await client.call_tool("route_intent", {"user_text": "check my phone battery"})
                node_info["sample_route_intent"] = json.loads(_unwrap(ri))
            summary["nodes"][name] = node_info

    if "nested_router" in endpoints:
        async with Client(endpoints["nested_router"]) as router_client:
            topo = await router_client.call_tool("list_mesh_topology", {})
            dispatched = await router_client.call_tool(
                "nested_dispatch",
                {"user_text": "check my phone battery", "preferred_phone": "xt2271dl"},
            )
            alert = await router_client.call_tool(
                "relay_condensed_alert",
                {
                    "raw_alert": "Docker build for ctr-local-microllm-llama-cpp-edge completed cleanly on Locutus with zero secret leaks.",
                    "target_phone": "xt2271dl",
                    "title": "Build Complete",
                },
            )
            summary["nested_flow"] = {
                "topology": json.loads(_unwrap(topo)),
                "nested_dispatch": json.loads(_unwrap(dispatched)),
                "relay_condensed_alert": json.loads(_unwrap(alert)),
            }

    return summary


async def _wait_for_port(url: str, timeout_s: float = 12.0) -> None:
    deadline = time.time() + timeout_s
    last_err: Exception | None = None
    while time.time() < deadline:
        try:
            async with Client(url) as client:
                await client.list_tools()
                return
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(0.35)
    raise RuntimeError(f"Timed out waiting for MCP server at {url}: {last_err}")


def run_local_smoke_test() -> dict[str, Any]:
    here = Path(__file__).resolve().parent
    procs: list[subprocess.Popen[str]] = []
    env_base = os.environ.copy()
    env_base["MCP_TRANSPORT"] = "http"

    specs = [
        ("phone_mcp.py", {"MCP_PORT": "18000", "EDGE_NODE_NAME": "XT2271DL-Edge"}),
        ("microllm_mcp.py", {"MCP_PORT": "18010", "MICROLLM_FALLBACK_RULES": "1"}),
        (
            "nested_microllm_router_mcp.py",
            {
                "MCP_PORT": "18020",
                "XT2271DL_MCP_URL": "http://127.0.0.1:18000/mcp",
                "MICROLLM_MCP_URL": "http://127.0.0.1:18010/mcp",
            },
        ),
    ]

    try:
        for script_name, extra_env in specs:
            p_env = {**env_base, **extra_env}
            proc = subprocess.Popen(
                [sys.executable, str(here / script_name)],
                env=p_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            procs.append(proc)

        endpoints = {
            "xt2271dl_phone": "http://127.0.0.1:18000/mcp",
            "microllm_worker": "http://127.0.0.1:18010/mcp",
            "nested_router": "http://127.0.0.1:18020/mcp",
        }

        async def _boot_and_test() -> dict[str, Any]:
            for url in endpoints.values():
                await _wait_for_port(url)
            return await verify_mesh(endpoints)

        return asyncio.run(_boot_and_test())
    finally:
        for proc in procs:
            proc.terminate()
        for proc in procs:
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Nested Micro-LLM FastMCP Mesh")
    parser.add_argument("--local-smoke", action="store_true", help="Spawn all 3 MCP servers locally and test nested routing")
    args = parser.parse_args()

    if args.local_smoke:
        report = run_local_smoke_test()
    else:
        report = asyncio.run(verify_mesh(DEFAULT_EDGE_NODES))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
