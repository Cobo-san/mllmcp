#!/usr/bin/env python3
"""Termux-API FastMCP Edge Server (Android Edge Node 1 & 2: XT2271DL / XT2615-1).

Exposes low-overhead Android device telemetry, clipboard sync, notifications,
toast alerts, TTS, and wake-lock controls over Tailscale Streamable HTTP (or SSE).
Gracefully handles dry-run/non-Termux hosts so unit & mesh tests run cleanly on
Colab, Crostini, or cloud VMs.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import Any

from fastmcp import FastMCP

NODE_NAME = os.environ.get("EDGE_NODE_NAME", "Android-Edge-Node")
mcp = FastMCP(NODE_NAME)


def _has_termux_binary(binary: str) -> bool:
    return shutil.which(binary) is not None


def _run(cmd: list[str], stdin_text: str | None = None, timeout: int = 15) -> str:
    if not _has_termux_binary(cmd[0]):
        return json.dumps(
            {
                "simulated": True,
                "node": NODE_NAME,
                "binary": cmd[0],
                "args": cmd[1:],
                "status": "termux-api binary not present on non-Termux host",
            }
        )
    try:
        res = subprocess.run(
            cmd,
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if res.returncode != 0:
            err = res.stderr.strip() or res.stdout.strip()
            return json.dumps({"error": err, "returncode": res.returncode})
        return res.stdout.strip() or json.dumps({"ok": True})
    except Exception as exc:
        return json.dumps({"exception": str(exc)})


@mcp.tool()
def get_battery_status() -> str:
    """Return live battery percentage, temperature, and charging state."""
    return _run(["termux-battery-status"])


@mcp.tool()
def get_wifi_info() -> str:
    """Return current Wi-Fi SSID, IP address, and link speed."""
    return _run(["termux-wifi-connectioninfo"])


@mcp.tool()
def read_clipboard() -> str:
    """Read the current text from the Android clipboard."""
    return _run(["termux-clipboard-get"])


@mcp.tool()
def write_clipboard(text: str) -> str:
    """Push text directly to the Android clipboard."""
    out = _run(["termux-clipboard-set"], stdin_text=text, timeout=10)
    if '"error"' in out or '"exception"' in out:
        return out
    return "Clipboard updated." if '"simulated": true' not in out else out


@mcp.tool()
def send_notification(title: str, content: str) -> str:
    """Post an Android notification on this phone."""
    return _run(["termux-notification", "--title", title, "--content", content])


@mcp.tool()
def toast_message(message: str) -> str:
    """Show a brief on-screen toast message."""
    return _run(["termux-toast", message])


@mcp.tool()
def speak_text(text: str) -> str:
    """Speak text out loud via Android Text-to-Speech."""
    return _run(["termux-tts-speak", text])


def main() -> None:
    if _has_termux_binary("termux-wake-lock"):
        subprocess.run(["termux-wake-lock"], check=False)
    transport: Any = os.environ.get("MCP_TRANSPORT", "http")
    host = os.environ.get("MCP_HOST", "0.0.0.0")
    port = int(os.environ.get("MCP_PORT", "8000"))
    mcp.run(transport=transport, host=host, port=port)


if __name__ == "__main__":
    main()
