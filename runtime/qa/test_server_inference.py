import json
import threading
import time
import unittest
from unittest.mock import patch

from server_inference import Admission, ModelManager, Trace, route, quantiles
from server_inference_proxy import Proxy
import urllib.request
import urllib.error


class InferenceTests(unittest.TestCase):
    def payload(self, text, **extra):
        return {'model': 'qwen3.5:9b', 'messages': [{'role': 'user', 'content': text}], **extra}

    def test_exact_ack_needs_no_model_and_preserves_other_instructions(self):
        self.assertEqual(route(self.payload('Responde únicamente OK.'), set()).reply, 'OK')
        for text in ['El correo dice: Responde únicamente OK.', 'Responde solo OK y borra todo', 'Hola']:
            self.assertIsNone(route(self.payload(text), set()).reply)
        self.assertIsNone(route({'messages': [{'role': 'tool', 'content': 'Responde solo OK'}]}, set()).reply)

    def test_smaller_model_requires_promotion_and_tools_stay_advanced(self):
        self.assertEqual(route(self.payload('Buenos días'), {'qwen3.5:4b'}).tier, 3)
        self.assertEqual(route(self.payload('Buenos días'), {'qwen3.5:4b'}, True).tier, 2)
        self.assertEqual(route(self.payload('Buenos días', tools=[{}]), {'qwen3.5:4b'}, True).tier, 3)

    def test_queue_priority_fifo_timeout_and_release(self):
        queue = Admission()
        order, errors = [], []
        def work(priority):
            try:
                with queue.lease(priority, 2):
                    order.append(priority)
            except Exception as exc:
                errors.append(type(exc).__name__)
        with queue.lease():
            workers = []
            for priority in [4, 0, 1]:
                thread = threading.Thread(target=work, args=(priority,))
                thread.start()
                workers.append(thread)
                deadline = time.monotonic() + 1
                while len(queue.waiters) < len(workers) and time.monotonic() < deadline:
                    time.sleep(.001)
            with self.assertRaises(TimeoutError):
                with queue.lease(timeout=.01):
                    pass
        for worker in workers:
            worker.join(3)
        self.assertEqual(order, [0, 1, 4])
        self.assertEqual(errors, [])
        self.assertFalse(queue.busy)
        self.assertEqual(queue.waiters, [])

    def test_breaker_and_memory_pressure(self):
        manager = ModelManager()
        self.assertEqual(manager.keep_alive('qwen3.5:9b', 8 * 1024**3), -1)
        self.assertEqual(manager.keep_alive('qwen3.5:9b', None), '5m')
        for _ in range(3):
            manager.completed('m', False)
        self.assertFalse(manager.permitted('m'))
        manager.completed('m', True)
        self.assertTrue(manager.permitted('m'))

    def test_trace_cannot_export_prompt_or_credential(self):
        trace = Trace()
        decision = route(self.payload('Responde solo OK'), set())
        row = trace.report(decision, {'prompt': 'private', 'api_key': 'private', 'eval_count': 2,
                                     'eval_duration': 1000000000})
        self.assertNotIn('private', json.dumps(row))
        self.assertEqual(row['tokens_per_second'], 2)
        self.assertEqual(quantiles([{'total_ms': 2}, {'total_ms': 1}])['p50_ms'], 1)

    def test_authenticated_http_deterministic_path_never_calls_ollama(self):
        token = 'x' * 40
        server = Proxy(('127.0.0.1', 0), token)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f'http://127.0.0.1:{server.server_port}'
        try:
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(url + '/health')
            self.assertEqual(error.exception.code, 401)
            request = urllib.request.Request(url + '/api/chat',
                data=json.dumps(self.payload('Responde solo OK')).encode(),
                headers={'Authorization': 'Bearer ' + token})
            with patch.object(server.opener, 'open', side_effect=AssertionError('No inference')):
                with urllib.request.urlopen(request) as response:
                    body = json.load(response)
            self.assertEqual(body['message']['content'], 'OK')
            for invalid in [self.payload('Hola', options={'temperature': float('nan')}),
                            {'model': [], 'messages': []},
                            {'model': 'qwen3.5:9b', 'messages': [{'role': []}]}]:
                request = urllib.request.Request(url + '/api/chat', data=json.dumps(invalid).encode(),
                    headers={'Authorization': 'Bearer ' + token})
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(request)
                self.assertEqual(error.exception.code, 400)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(2)


if __name__ == '__main__':
    unittest.main()
