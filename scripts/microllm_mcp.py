#!/usr/bin/env python3
from http.server import BaseHTTPRequestHandler, HTTPServer
import json, os, urllib.request

LLAMA_URL = os.environ.get("LLAMA_URL", "http://127.0.0.1:8080/v1/chat/completions")
PORT = int(os.environ.get("MCP_PORT", "8010"))

def call_llama(prompt: str, max_tokens: int = 256) -> str:
    payload = json.dumps({
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
    }).encode("utf-8")
    req = urllib.request.Request(
        LLAMA_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]

class MCPHandler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: dict):
        raw = json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"status": "ok", "backend": LLAMA_URL})
        else:
            self._send(200, {"service": "microllm-edge", "port": PORT})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        method = req.get("method", "")
        req_id = req.get("id")

        if method == "tools/list":
            self._send(200, {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "tools": [{
                        "name": "chat",
                        "description": "Query local Qwen 2.5 0.5B via llama-server",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "prompt": {"type": "string"},
                                "max_tokens": {"type": "integer", "default": 256},
                            },
                            "required": ["prompt"],
                        },
                    }]
                },
            })
        elif method == "tools/call":
            args = req.get("params", {}).get("arguments", {})
            text = call_llama(args.get("prompt", ""), args.get("max_tokens", 256))
            self._send(200, {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": text}]},
            })
        else:
            text = call_llama(req.get("prompt", ""), req.get("max_tokens", 256))
            self._send(200, {"response": text})

if __name__ == "__main__":
    HTTPServer(("0.0.0.0", PORT), MCPHandler).serve_forever()
