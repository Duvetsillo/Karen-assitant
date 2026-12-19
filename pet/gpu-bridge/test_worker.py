import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from worker import Admission, ThreadingHTTPServer, handler, parse_chat, read_policy


class WorkerTest(unittest.TestCase):
    def test_idle_fullscreen_and_markers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            admission = Admission(path, read_policy(path))
            with patch("worker.idle_seconds", return_value=1), patch("worker.fullscreen", return_value=False):
                self.assertFalse(admission.available())
            with patch("worker.idle_seconds", return_value=120), patch("worker.fullscreen", return_value=True):
                self.assertFalse(admission.available())
            with patch("worker.idle_seconds", return_value=120), patch("worker.fullscreen", return_value=False):
                self.assertTrue(admission.available())
                (path / "paused").touch()
                self.assertFalse(admission.available())
                (path / "stop").touch()
                self.assertFalse(admission.ready())

    def test_bounds_and_nonresident_model(self):
        obj = {"messages": [{"role": "user", "content": "hola"}]}
        self.assertEqual(parse_chat(obj)["keep_alive"], 0)
        with self.assertRaises(ValueError):
            parse_chat(obj | {"options": {"num_predict": 161}})
        with self.assertRaises(ValueError):
            parse_chat(obj | {"messages": [{"role": "tool", "content": "dato"}]})

    def test_loopback_transport_and_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            admission = Admission(Path(directory), read_policy(Path(directory)))
            token = b"temporary-test-credential-not-a-secret"
            result = {"done": True, "message": {"content": "ejemplo"}}
            with ThreadingHTTPServer(("127.0.0.1", 0), handler(admission, token, lambda *_: result)) as server:
                worker = threading.Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    url = f"http://127.0.0.1:{server.server_port}"
                    with self.assertRaises(HTTPError) as denied:
                        urlopen(url + "/health", timeout=2)
                    self.assertEqual(denied.exception.code, 403)
                    request = Request(url + "/chat", json.dumps({
                        "messages": [{"role": "user", "content": "hola"}]
                    }).encode(), {"Authorization": "Bearer " + token.decode()})
                    with patch.object(admission, "ready", return_value=False):
                        with self.assertRaises(HTTPError) as busy:
                            urlopen(request, timeout=2)
                        self.assertEqual(busy.exception.code, 503)
                    with patch.object(admission, "ready", return_value=True):
                        with urlopen(request, timeout=2) as response:
                            self.assertEqual(json.load(response), result)
                finally:
                    server.shutdown()
                    worker.join()
