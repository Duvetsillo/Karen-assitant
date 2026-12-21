import json
import base64
import io
import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from worker import Admission, ThreadingHTTPServer, gpu_metrics, handler, parse_chat, read_policy


class WorkerTest(unittest.TestCase):
    @patch("worker.foreground_edge_covers_monitor", return_value=False)
    @patch("worker.input_desktop_available", return_value=True)
    @patch("worker.process_names", return_value=set())
    def test_idle_fullscreen_and_markers(self, _processes, _desktop, _edge):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            admission = Admission(path, read_policy(path))
            with patch("worker.idle_seconds", return_value=1), patch("worker.fullscreen_signal", return_value=None):
                self.assertFalse(admission.available())
                self.assertEqual(admission.desktop_status()[1], 'user_active')
            with patch("worker.idle_seconds", return_value=120), patch("worker.fullscreen_signal", return_value='shell_busy'):
                self.assertFalse(admission.available())
                self.assertEqual(admission.desktop_status()[0]['fullscreen_signal'], 'shell_busy')
            with patch("worker.idle_seconds", return_value=120), patch("worker.fullscreen_signal", return_value=None):
                self.assertTrue(admission.available())
                self.assertEqual(admission.policy['max_gpu_percent'], 100)
                (path / "paused").touch()
                self.assertFalse(admission.available())
                (path / "stop").touch()
                self.assertFalse(admission.ready())

    def test_status_reports_real_reasons_without_names_or_probe_on_blocked_admission(self):
        gpu = {"vram_total_mib": 6144, "vram_free_mib": 4900, "gpu_percent": 2,
               "gpu_temperature_c": 40, "encoder_percent": 0, "decoder_percent": 0}
        with tempfile.TemporaryDirectory() as directory, patch("worker.input_desktop_available", return_value=True), \
                patch("worker.idle_seconds", return_value=120), patch("worker.fullscreen_signal", return_value=None), \
                patch("worker.process_names", return_value={"sunshine.exe", "private-client.exe"}) as processes, \
                patch("worker.gpu_metrics", return_value=gpu) as graphics, \
                patch("worker.memory_metrics", return_value={"ram_total_mib": 16000, "ram_free_mib": 5000}), \
                patch("worker.urlopen") as ollama:
            admission = Admission(Path(directory), read_policy(Path(directory)))
            self.assertFalse(admission.ready())
            graphics.assert_not_called()
            status = admission.status(False)
            self.assertFalse(status["ready"])
            self.assertEqual(status["reason"], "stream_process_present")
            self.assertTrue(status["metrics"]["stream_process_present"])
            self.assertNotIn("private-client", json.dumps(status))
            ollama.assert_not_called()
            processes.return_value = set()
            graphics.return_value = gpu | {"encoder_percent": 10}
            self.assertEqual(admission.status(False)["reason"], "video_engine_busy")
            ollama.assert_not_called()
            graphics.side_effect = OSError("private-path")
            self.assertEqual(admission.status(False)["reason"], "telemetry_unavailable")
            graphics.side_effect = None
            graphics.return_value = gpu
            self.assertEqual(admission.status(True)["reason"], "job_running")
            ollama.assert_not_called()
            ollama.return_value.__enter__.return_value.read.return_value = b'{"models":[]}'
            ready = admission.status(False)
            self.assertTrue(ready["ready"])
            self.assertIsNone(ready["reason"])

    def test_nvidia_decimal_temperature_and_missing_engine_telemetry(self):
        with patch("worker.command", return_value="6144, 5229, 0, 38.50, 0, 0\r\n"):
            self.assertEqual(gpu_metrics()["gpu_temperature_c"], 38.5)
        with patch("worker.command", return_value="6144, 5229, 0, 38.50, N/A, 0"):
            with self.assertRaises(ValueError):
                gpu_metrics()

    def test_non_interactive_session_cannot_admit(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch("worker.input_desktop_available", return_value=False), patch("worker.process_names") as names:
            admission = Admission(Path(directory), read_policy(Path(directory)))
            self.assertFalse(admission.ready())
            names.assert_not_called()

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
                    with closing(denied.exception):
                        self.assertEqual(denied.exception.code, 403)
                    status = url + "/v1/status"
                    with patch.object(admission, "status", return_value={"version": 1}) as sample:
                        with self.assertRaises(HTTPError) as forbidden:
                            urlopen(status, timeout=2)
                        with closing(forbidden.exception):
                            self.assertEqual(forbidden.exception.code, 403)
                        sample.assert_not_called()
                        headers = {"Authorization": "Bearer " + token.decode()}
                        with urlopen(Request(status, headers=headers), timeout=2) as response:
                            self.assertEqual(response.headers["Cache-Control"], "no-store")
                            self.assertEqual(json.load(response), {"version": 1})
                        sample.assert_called_once_with(False)
                    request = Request(url + "/chat", json.dumps({
                        "messages": [{"role": "user", "content": "hola"}]
                    }).encode(), {"Authorization": "Bearer " + token.decode()})
                    with patch.object(admission, "ready", return_value=False):
                        with self.assertRaises(HTTPError) as busy:
                            urlopen(request, timeout=2)
                        with closing(busy.exception):
                            self.assertEqual(busy.exception.code, 503)
                    with patch.object(admission, "ready", return_value=True):
                        with urlopen(request, timeout=2) as response:
                            self.assertEqual(json.load(response), result)
                finally:
                    server.shutdown()
                    worker.join()

    def test_chat_reclaims_background_slot(self):
        class Background:
            def run(self, _, available):
                started.set()
                until = time.monotonic() + 2
                while available() and time.monotonic() < until:
                    time.sleep(0.01)
                if not available():
                    yielded.set()
                return None

        started = threading.Event()
        yielded = threading.Event()
        with tempfile.TemporaryDirectory() as directory:
            admission = Admission(Path(directory), read_policy(Path(directory)))
            token = b"temporary-test-credential-not-a-secret"
            with ThreadingHTTPServer(("127.0.0.1", 0), handler(admission, token, transcription=Background())) as server:
                worker = threading.Thread(target=server.serve_forever, daemon=True)
                worker.start()
                url = f"http://127.0.0.1:{server.server_port}"
                headers = {"Authorization": "Bearer " + token.decode()}
                job = Request(url + "/v1/jobs/transcribe", json.dumps({
                    "id": "a" * 32, "pcm16": base64.b64encode(bytes(3200)).decode()
                }).encode(), headers)

                def submit():
                    try:
                        with urlopen(job, timeout=3):
                            pass
                    except HTTPError as failure:
                        failure.close()

                background = threading.Thread(target=submit, daemon=True)
                try:
                    with patch.object(admission, "ready", return_value=True), patch.object(admission, "available", return_value=True):
                        background.start()
                        self.assertTrue(started.wait(2))
                        chat = Request(url + "/chat", b"{}", headers)
                        with self.assertRaises(HTTPError) as busy:
                            urlopen(chat, timeout=2)
                        with closing(busy.exception):
                            self.assertEqual(busy.exception.code, 503)
                        self.assertTrue(yielded.wait(2))
                finally:
                    server.shutdown()
                    if background.ident is not None:
                        background.join()
                    worker.join()


class VideoBudgetTests(unittest.TestCase):
    def test_small_video_load_is_allowed_but_above_threshold_is_blocked(self):
        admission = Admission(Path('.'), read_policy(Path('.')))
        metrics = {'encoder_percent': 5, 'decoder_percent': 0, 'vram_free_mib': 5000,
                   'gpu_percent': 0, 'ram_free_mib': 4000}
        with patch("worker.urlopen", return_value=io.BytesIO(b'{"models":[]}')):
            self.assertIsNone(admission.resource_block(metrics))
        with patch("worker.urlopen", return_value=io.BytesIO(b'{"models":[]}')):
            self.assertEqual(admission.resource_block(metrics | {'encoder_percent': 6}), 'video_engine_busy')
        with patch("worker.urlopen", return_value=io.BytesIO(b'{"models":[]}')):
            self.assertEqual(admission.resource_block(metrics | {'decoder_percent': 6}), 'video_engine_busy')
        edge = metrics | {'edge_fullscreen_exception': True, 'game_process_present': False,
                          'stream_process_present': False, 'decoder_percent': 50}
        with patch("worker.urlopen", return_value=io.BytesIO(b'{"models":[]}')):
            self.assertIsNone(admission.resource_block(edge))
        self.assertEqual(admission.resource_block(edge | {'encoder_percent': 6}), 'video_engine_busy')
        self.assertEqual(admission.resource_block(edge | {'stream_process_present': True}), 'video_engine_busy')
        self.assertEqual(admission.resource_block(edge | {'game_process_present': True}), 'video_engine_busy')
