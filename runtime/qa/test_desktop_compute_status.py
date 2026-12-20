from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import unittest
from unittest.mock import patch

from desktop_compute_status import poll_compute_offer, poll_compute_status


TOKEN = "a" * 40
STATUS = {"version": 1, "ttl_seconds": 10, "ready": True, "job_running": False, "reason": None}


@contextmanager
def endpoint(status, code=200):
    requests = []
    payload = json.dumps(status).encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append((self.path, self.headers.get("Authorization")))
            self.send_response(code)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield server.server_port, requests
        finally:
            server.shutdown()
            thread.join()


class ComputeOfferTest(unittest.TestCase):
    def test_read_only_status_shows_blocked_worker_without_leaking_private_fields(self):
        status = STATUS | {'ready': False, 'reason': 'gaming_or_fullscreen',
                           'metrics': {'vram_free_mib': 5210, 'vram_total_mib': 6144, 'gpu_percent': 0,
                                       'foreground_title': 'private', 'ram_total_mib': -2}}
        with endpoint(status) as (port, _):
            value = poll_compute_status(port, TOKEN)
            self.assertEqual(value['reason'], 'gaming_or_fullscreen')
            self.assertEqual(value['metrics'], {'vram_total_mib': 6144, 'vram_free_mib': 5210, 'gpu_percent': 0})
            self.assertIsNone(poll_compute_offer(port, TOKEN))

    def test_authorized_loopback_offer_uses_local_monotonic_expiration(self):
        with endpoint(STATUS) as (port, requests), patch(
                "desktop_compute_status.time.monotonic", side_effect=[100, 101, 109, 110]):
            offer = poll_compute_offer(port, TOKEN)
            self.assertEqual(requests, [("/v1/status", "Bearer " + TOKEN)])
            self.assertEqual(offer.expires_at, 110)
            self.assertTrue(offer.current())
            self.assertFalse(offer.current())

    def test_unsafe_or_expired_responses_cannot_offer_compute(self):
        cases = [
            (STATUS | {"ready": False}, 200), (STATUS | {"job_running": True}, 200),
            (STATUS | {"version": True}, 200), (STATUS | {"ttl_seconds": 11}, 200),
            (STATUS | {"metrics": "x" * 2100}, 200), (STATUS, 403), (STATUS, 302),
        ]
        for value, code in cases:
            with self.subTest(code=code, fields=list(value)), endpoint(value, code) as (port, requests):
                self.assertIsNone(poll_compute_offer(port, TOKEN))
                self.assertEqual(len(requests), 1)
        with endpoint(STATUS) as (port, _), patch(
                "desktop_compute_status.time.monotonic", side_effect=[100, 111]):
            self.assertIsNone(poll_compute_offer(port, TOKEN))
        self.assertIsNone(poll_compute_offer(port, TOKEN))
