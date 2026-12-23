"""Standalone Agent Container Gateway for Cobo-San Mirror 3 Environment & Extensions Manager Agent (Port 8084) (ctr-agent-mirror3-env-manager)."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json, os

MANIFEST = json.loads(open('/app/container_manifest.json', encoding='utf-8').read())

class AgentHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps({'status': 'healthy', 'agent_container': MANIFEST}).encode())

    def do_POST(self):
        length = int(self.headers.get('Content-Length', '0'))
        body = json.loads(self.rfile.read(length).decode('utf-8') or '{}')
        resp = {
            'status': 'accepted',
            'agent': MANIFEST['agent_slug'],
            'bound_model': MANIFEST['bound_model'],
            'task_received': body.get('task', ''),
        }
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(resp).encode())

if __name__ == '__main__':
    HTTPServer(('0.0.0.0', int(os.environ.get('PORT', 8084))), AgentHandler).serve_forever()
