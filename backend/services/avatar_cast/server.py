"""Standalone self-hosted server for the master cast (stdlib only, CPU only).

    CREATORONE_CAST_TOKENS="director-secret:director,pipeline-secret:system" \
    CREATORONE_CAST_DB=/data/cast.sqlite3 python -m avatar_cast serve --host 0.0.0.0 --port 8740

Serves the cast-management screen at / and the API at /api/avatar-cast/... (same API as the FastAPI router).
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlparse

from .api import CastAPI

UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ui', 'index.html')
MAX_BODY = 2 * 1024 * 1024


def make_handler(api):
    class H(BaseHTTPRequestHandler):
        server_version = 'FlixSyncTVCast/1'

        def log_message(self, *a):
            pass

        def _send(self, code, payload, ctype='application/json'):
            data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False, default=str).encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', ctype + ('; charset=utf-8' if 'json' in ctype or 'html' in ctype else ''))
            self.send_header('Content-Length', str(len(data)))
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)

        def _do(self, method):
            u = urlparse(self.path)
            if method == 'GET' and u.path in ('/', '/index.html', '/cast-manager'):
                return self._send(200, open(UI, 'rb').read(), 'text/html')
            body = {}
            if method == 'POST':
                n = int(self.headers.get('Content-Length') or 0)
                if n > MAX_BODY:
                    return self._send(413, {'error': 'body too large'})
                try:
                    body = json.loads(self.rfile.read(n) or b'{}')
                except ValueError:
                    return self._send(400, {'error': 'body must be JSON'})
            code, payload = api.handle(method, u.path, dict(parse_qsl(u.query)), body, self.headers.get('X-Cast-Token'))
            self._send(code, payload)

        def do_GET(self):
            self._do('GET')

        def do_POST(self):
            self._do('POST')

    return H


def serve(host='127.0.0.1', port=8740, api=None):
    api = api or CastAPI()
    try:
        from . import legacy
        legacy.record_in_store(api.store)     # older engine's invented ACTOR021-050 kept as flagged records
    except Exception:
        pass
    httpd = ThreadingHTTPServer((host, port), make_handler(api))
    print('FlixSyncTV master cast on http://%s:%d  (db %s)' % (host, port, api.store.path), flush=True)
    httpd.serve_forever()
