import http.client
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from server_inference_proxy import Proxy
from windows_compute import WindowsCompute


class WindowsComputeBoundaryTests(unittest.TestCase):
    def test_canonical_turn_never_transmits_bootstrap_history_or_preferences(self):
        compute = WindowsCompute('a' * 40)
        compact = {'messages': [{'role': 'system', 'content': 'private bootstrap'},
                                {'role': 'user', 'content': 'Muchas gracias.'}],
                   'options': {'num_ctx': 8192, 'num_predict': 384}}
        original = {'messages': [*compact['messages'][:-1], {'role': 'assistant', 'content': 'private history'},
                                 compact['messages'][-1]]}
        result = {'done': True}
        with patch.object(compute, 'chat', return_value=result) as chat:
            self.assertIs(compute.evaluated(compact, 'social', original, lambda *_: True), result)
            messages, budget = chat.call_args.args
            self.assertEqual(messages[-1], {'role': 'user', 'content': 'Muchas gracias.'})
            self.assertNotIn('private', repr(messages))
            self.assertEqual(budget, {'num_ctx': 4096, 'num_predict': 160})

    def test_private_and_reasoning_turns_stay_on_ct101(self):
        compute = WindowsCompute('a' * 40)
        compact = {'messages': [{'role': 'user', 'content': 'Hoy me siento muy cansado.'}], 'options': {}}
        with patch.object(compute, 'chat') as chat:
            self.assertIsNone(compute.evaluated(compact, 'conversation', compact, lambda *_: True))
            compact.update(think=True, messages=[{'role': 'user', 'content': 'Muchas gracias.'}])
            self.assertIsNone(compute.evaluated(compact, 'social', compact, lambda *_: True))
            chat.assert_not_called()

    def test_stale_offer_cannot_open_inference_connection(self):
        compute = WindowsCompute('a' * 40)
        with patch('windows_compute.poll_compute_offer', return_value=None), \
                patch('windows_compute.urllib.request.build_opener') as connection:
            self.assertIsNone(compute.chat([], {}))
            connection.assert_not_called()


class WindowsComputeProxyTests(unittest.TestCase):
    def test_proxy_selects_gpu_and_falls_back_to_cpu_in_same_http_entry_point(self):
        auth = {'Authorization': 'Bearer ' + 'p' * 40}
        def response(model):
            return {'model': model, 'done': True, 'done_reason': 'stop',
                    'message': {'role': 'assistant', 'content': 'Con gusto.'}}

        with TemporaryDirectory() as directory:
            bootstrap = {'AGENTS.md': 'Sin acciones.', 'SOUL.md': 'Calma.',
                         'IDENTITY.md': 'Karen.', 'USER.md': 'Preferencia privada.'}
            for name, content in bootstrap.items():
                (Path(directory) / name).write_text(content, encoding='utf-8')
            with Proxy(('127.0.0.1', 0), 'p' * 40, True, directory, 2, {'social'}) as proxy:
                proxy.catalog = {'qwen3.5:2b', 'qwen3.5:4b', 'qwen3.5:9b'}
                proxy.catalog_until = float('inf')
                proxy.cache_enabled = False
                proxy.windows_compute = WindowsCompute('w' * 40)
                thread = Thread(target=proxy.serve_forever, daemon=True)
                thread.start()
                try:
                    data = json.dumps({'model': 'qwen3.5:9b', 'stream': False, 'messages': [
                        {'role': 'system', 'content': '\n'.join(bootstrap.values())},
                        {'role': 'user', 'content': 'Muchas gracias.'}]})
                    gpu = {**response('qwen3.5:4b'), 'worker_ttft_ms': 24}
                    cpu = response('qwen3.5:2b')
                    with patch('server_inference_proxy.available_memory', return_value=16 * 1024**3), \
                            patch.object(proxy.windows_compute, 'chat', side_effect=[gpu, None]), \
                            patch.object(proxy.opener, 'open', return_value=io.BytesIO(json.dumps(cpu).encode())) as ollama:
                        for expected in (gpu, cpu):
                            client = http.client.HTTPConnection('127.0.0.1', proxy.server_port, timeout=3)
                            try:
                                client.request('POST', '/api/chat', data, auth)
                                with client.getresponse() as reply:
                                    self.assertEqual(reply.status, 200)
                                    self.assertEqual(json.load(reply), expected)
                            finally:
                                client.close()
                        ollama.assert_called_once()
                finally:
                    proxy.shutdown()
                    thread.join(2)
