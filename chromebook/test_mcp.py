#!/usr/bin/env python3
import json, urllib.request

URL = "http://127.0.0.1:8010"

def post(payload):
    req = urllib.request.Request(
        URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))

if __name__ == "__main__":
    print("HEALTH:", urllib.request.urlopen(f"{URL}/health").read().decode())
    print("LIST:", json.dumps(post({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}), indent=2))
    print("CALL:", json.dumps(post({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": "chat", "arguments": {"prompt": "Reply with: edge node online", "max_tokens": 32}},
    }), indent=2))
