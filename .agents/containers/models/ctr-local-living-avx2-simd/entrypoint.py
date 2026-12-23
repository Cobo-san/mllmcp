"""Container gateway entrypoint for avx2-native-simd-cpu-engine (ctr-local-living-avx2-simd)."""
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
    HTTPServer(('0.0.0.0', int(os.environ.get('PORT', 8098))), Handler).serve_forever()
