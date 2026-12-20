"""Content privacy, real HTTP event paths and observer failure isolation."""
import io
import json
from pathlib import Path
import sys
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server_inference_proxy import Proxy
from server_neural import NeuralServer, Sampler
from server_neural_events import NeuralEvents


class NeuralTests(unittest.TestCase):
    def test_ring_coalesces_tokens_and_reports_retention_and_restart(self):
        bus = NeuralEvents()
        for _ in range(500):
            bus.emit('r', 'generating', 'qwen3.5:9b')
        self.assertEqual(bus.snapshot()['cursor'], 1)
        for i in range(200):
            bus.emit(str(i), 'idle')
        snapshot = bus.snapshot()
        self.assertEqual(len(snapshot['events']), 128)
        self.assertTrue(snapshot['reset_required'])
        self.assertNotEqual(bus.epoch, NeuralEvents().epoch)
        bus.finish('r', {'total_ms': 5, 'prompt': 'private', 'tokens_per_second': 7}, 'qwen3.5:9b')
        self.assertNotIn('private', json.dumps(bus.snapshot()))
        self.assertEqual(bus.snapshot()['active'], [])

    def test_http_stream_exports_real_phases_and_metrics_without_content(self):
        proxy = Proxy(('127.0.0.1', 0), 'x' * 40)
        proxy.catalog = {'qwen3.5:9b'}
        proxy.catalog_until = float('inf')
        thread = threading.Thread(target=proxy.serve_forever, daemon=True)
        thread.start()
        url = f'http://127.0.0.1:{proxy.server_port}'
        def read(path):
            return json.load(urllib.request.urlopen(urllib.request.Request(url + path,
                headers={'Authorization': 'Bearer ' + 'x' * 40})))
        try:
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(url + '/neural/snapshot?after=0')
            self.assertEqual(error.exception.code, 401)
            chunks = [{'message': {'content': 'private reply'}},
                      {'done': True, 'eval_count': 4, 'eval_duration': 2_000_000_000}]
            data = io.BytesIO(b''.join(json.dumps(c).encode() + b'\n' for c in chunks))
            payload = {'model': 'qwen3.5:9b', 'messages': [{'role': 'user', 'content': 'private question 17+26'}], 'stream': True}
            request = urllib.request.Request(url + '/api/chat', data=json.dumps(payload).encode(),
                headers={'Authorization': 'Bearer ' + 'x' * 40})
            with patch.object(proxy.opener, 'open', return_value=data):
                with urllib.request.urlopen(request) as response:
                    self.assertIn(b'private reply', response.read())
            value = read('/neural/snapshot?after=0')
            self.assertEqual([e['state'] for e in value['events']], ['routing', 'processing', 'generating', 'idle'])
            self.assertEqual(value['last']['tokens_per_second'], 2)
            self.assertNotIn('private', json.dumps(value))
            self.assertEqual(value['active'], [])
            request.data = json.dumps({**payload, 'stream': False}).encode()
            with patch.object(proxy.opener, 'open', side_effect=OSError('private failure')):
                with self.assertRaises(urllib.error.HTTPError):
                    urllib.request.urlopen(request)
            self.assertEqual(read('/neural/snapshot?after=0')['events'][-1]['state'], 'error')
        finally:
            proxy.shutdown(); proxy.server_close(); thread.join(2)

    def test_sampler_disconnect_reconnect_and_new_epoch(self):
        sampler = Sampler('x' * 40)
        sampler.slow_at = float('inf')
        bus = NeuralEvents()
        with patch.object(sampler, 'read', side_effect=OSError()):
            sampler.poll()
        self.assertEqual(sampler.snapshot()[1]['backend'], 'disconnected')
        bus.emit('r', 'processing', 'qwen3.5:9b')
        with patch.object(sampler, 'read', return_value=bus.snapshot()):
            sampler.poll()
        self.assertEqual(sampler.snapshot()[1]['backend'], 'connected')
        self.assertTrue(sampler.snapshot()[1]['reset_required'])
        self.assertEqual(sampler.snapshot()[1]['active'][0]['state'], 'processing')

    def test_lan_http_is_read_only_origin_guarded_and_sse_resyncs(self):
        sampler = Sampler('x' * 40)
        server = NeuralServer(('127.0.0.1', 0), sampler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f'http://127.0.0.1:{server.server_port}'
        try:
            with urllib.request.urlopen(url + '/') as response:
                self.assertIn(b'Neural Core', response.read())
                self.assertIn("connect-src 'self'", response.headers['Content-Security-Policy'])
            with urllib.request.urlopen(url + '/command-center/') as response:
                self.assertIn('Centro de mando'.encode(), response.read())
                self.assertEqual(response.headers['Cache-Control'], 'no-store')
            with urllib.request.urlopen(url + '/command-center/app.js') as response:
                self.assertIn(b'new EventSource("/events")', response.read())
            for request, status in [
                (urllib.request.Request(url + '/events', headers={'Origin': 'http://evil.invalid'}), 403),
                (urllib.request.Request(url + '/health', headers={'Host': 'evil.invalid'}), 403),
                (urllib.request.Request(url + '/api/chat', data=b'{}'), 501),
                (urllib.request.Request(url + '/../../etc/passwd'), 404),
                (urllib.request.Request(url + '/command-center/finance.sqlite'), 404)]:
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(request)
                self.assertEqual(error.exception.code, status)
            for _ in range(2):
                with urllib.request.urlopen(url + '/events', timeout=3) as response:
                    self.assertEqual(response.readline(), b'retry: 2000\n')
                    response.readline()
                    self.assertEqual(response.readline(), b'event: snapshot\n')
                    self.assertEqual(json.loads(response.readline()[6:])['backend'], 'disconnected')
        finally:
            sampler.stop.set();server.shutdown();server.server_close();thread.join(2)


if __name__ == '__main__':
    unittest.main()
