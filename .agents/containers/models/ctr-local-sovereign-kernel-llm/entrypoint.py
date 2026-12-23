"""Container gateway entrypoint for sovereign-airgapped-gemma3-4b-it (ctr-local-sovereign-kernel-llm)."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json, os

MANIFEST = json.loads(open('/app/container_manifest.json', encoding='utf-8').read())

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps({'status': 'healthy', 'container': MANIFEST}).encode())

if __name__ == '__main__':
    HTTPServer(('0.0.0.0', int(os.environ.get('PORT', 8099))), Handler).serve_forever()
