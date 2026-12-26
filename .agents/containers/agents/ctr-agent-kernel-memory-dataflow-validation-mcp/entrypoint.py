"""MCP Kernel Gateway for ctr-agent-kernel-memory-dataflow-validation-mcp (kernel-memory-dataflow-validation-mcp-agent) on port 8103."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json, os

MANIFEST = json.loads(open('/app/container_manifest.json', encoding='utf-8').read())

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps({'status': 'ONLINE_ACTIVE', 'ipc_magic': '0x41494756', 'agent': MANIFEST}).encode())

if __name__ == '__main__':
    HTTPServer(('0.0.0.0', int(os.environ.get('PORT', 8103))), Handler).serve_forever()
