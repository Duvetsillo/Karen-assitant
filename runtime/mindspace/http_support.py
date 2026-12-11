"""Loopback-only HTTP utilities with bounded connections, bodies and exact origins."""
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import threading


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    # POSIX recovery after TIME_WAIT. Windows SO_REUSEADDR can share a live port.
    allow_reuse_address = os.name != 'nt'

    def __init__(self, address, handler, token):
        if address[0] != '127.0.0.1' or not isinstance(token, str) or len(token) < 32:
            raise ValueError('Loopback and a strong separate token are required')
        self.token_hash = hashlib.sha256(token.encode()).digest()
        self.slots = threading.BoundedSemaphore(16)
        super().__init__(address, handler)
        self.origin = 'http://127.0.0.1:' + str(self.server_port)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class LocalHandler(BaseHTTPRequestHandler):
    server_version = 'Mindspace'

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, *_):
        # No URLs, credentials, prompts or exception payloads in access logs.
        pass

    def respond(self, status, data, content_type='application/json; charset=utf-8'):
        body = data if isinstance(data, bytes) else json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; "
                         "connect-src 'self'; img-src 'self'; object-src 'none'; base-uri 'none'; "
                         "frame-ancestors 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def boundary(self, authenticated=True):
        if (self.headers.get('Host') != self.server.origin.removeprefix('http://') or
                self.headers.get('Origin') not in (None, self.server.origin) or
                self.headers.get('Sec-Fetch-Site') == 'cross-site'):
            self.respond(403, {'error': 'origin_denied'})
            return False
        if authenticated:
            supplied = self.headers.get('Authorization', '')
            expected = self.server.token_hash
            if not supplied.startswith('Bearer ') or not hmac.compare_digest(
                    hashlib.sha256(supplied[7:].encode()).digest(), expected):
                self.respond(401, {'error': 'authentication_required'})
                return False
        return True

    def body(self):
        length = int(self.headers.get('Content-Length', '0'))
        if (self.headers.get('Transfer-Encoding') or not 0 < length <= 65536 or
                self.headers.get_content_type() != 'application/json'):
            raise ValueError('Invalid body')
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise ValueError('Incomplete body')

        def reject_constant(_):
            raise ValueError('Non-finite JSON')

        value = json.loads(raw, parse_constant=reject_constant)
        if not isinstance(value, dict):
            raise ValueError('Expected object')
        return value
