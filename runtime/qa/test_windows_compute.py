import http.client
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from server_inference_proxy import Proxy
from windows_compute import WindowsCompute, public_windows_turn


class WindowsComputeBoundaryTests(unittest.TestCase):
    def test_public_turn_after_long_whatsapp_history_keeps_private_context_local(self):
        with TemporaryDirectory() as directory:
            parts = []
            for name in ('AGENTS.md', 'SOUL.md', 'IDENTITY.md', 'USER.md'):
                value = 'private ' + name
                (Path(directory) / name).write_text(value, encoding='utf-8')
                parts.append(value)
            messages = [{'role': 'system', 'content': '\n'.join(parts)}]
            messages += [{'role': 'assistant', 'content': 'private history'} for _ in range(12)]
            messages += [{'role': 'user', 'content':
                '[WhatsApp +123456789 Mon 2026-12-21 01:00 GMT-4] +123456789: ¿Cómo estás?'}]
            payload = {'model': 'qwen3.5:4b', 'messages': messages, 'tools': [{'secret': 'local'}]}
            selected = public_windows_turn(payload, directory, {'conversation'})
            self.assertIsNotNone(selected)
            profile, compact = selected
            self.assertEqual(profile, 'conversation')
            self.assertEqual(compact['messages'][-1]['content'], '¿Cómo estás?')
            with patch.object(WindowsCompute, 'chat', return_value={'done': True}) as chat:
                WindowsCompute('a' * 40).evaluated(
                    {**compact, 'options': {'num_ctx': 4096, 'num_predict': 128}},
                    profile, payload, lambda *_: True)
            self.assertNotIn('private', repr(chat.call_args))
            self.assertNotIn('+123456789', repr(chat.call_args))
            self.assertNotIn('secret', repr(chat.call_args))

    def test_public_turn_rejects_private_or_pending_tool_context(self):
        base = {'messages': [{'role': 'user', 'content': '¿Cómo estás con mis correos?'}]}
        self.assertIsNone(public_windows_turn(base, '.', {'conversation'}))
        pending = {'messages': [{'role': 'tool', 'content': 'resultado'},
                                {'role': 'user', 'content': '¿Cómo estás?'}]}
        self.assertIsNone(public_windows_turn(pending, '.', {'conversation'}))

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
    def test_stream_reports_incomplete_and_empty_replies(self):
        auth = {'Authorization': 'Bearer ' + 'p' * 40}
        payload = {'model': 'qwen3.5:4b', 'stream': True,
                   'messages': [{'role': 'user', 'content': 'Consulta técnica compleja'}]}
        samples = [
            [{'message': {'role': 'assistant', 'content': 'Parcial'}, 'done': False}],
            [{'message': {'role': 'assistant', 'content': ''}, 'done': True}],
            [{'message': {'role': 'assistant', 'content': '', 'tool_calls': [
                {'function': {'name': 'calendar', 'arguments': {}}}]}, 'done': True}],
        ]
        with TemporaryDirectory() as directory, Proxy(('127.0.0.1', 0), 'p' * 40, False, directory, 1, set()) as proxy:
            proxy.catalog = {'qwen3.5:4b', 'qwen3.5:9b'}
            proxy.catalog_until = float('inf')
            thread = Thread(target=proxy.serve_forever, daemon=True)
            thread.start()
            try:
                with patch.object(proxy.manager, 'completed'), patch.object(proxy.opener, 'open') as upstream:
                    for index, frames in enumerate(samples):
                        upstream.return_value = io.BytesIO(''.join(json.dumps(frame)+'\n' for frame in frames).encode())
                        client = http.client.HTTPConnection('127.0.0.1', proxy.server_port, timeout=5)
                        client.request('POST', '/api/chat', json.dumps(payload), auth)
                        with client.getresponse() as reply:
                            events = [json.loads(line) for line in reply.read().splitlines()]
                        client.close()
                        self.assertEqual('error' in events[-1], index < 2)
            finally:
                proxy.shutdown()
                thread.join(2)

    def test_long_public_turn_routes_to_windows_and_refusal_keeps_original(self):
        auth = {'Authorization': 'Bearer ' + 'p' * 40}
        with TemporaryDirectory() as directory:
            parts = []
            for name in ('AGENTS.md', 'SOUL.md', 'IDENTITY.md', 'USER.md'):
                content = 'private ' + name
                (Path(directory) / name).write_text(content, encoding='utf-8')
                parts.append(content)
            messages = [{'role': 'system', 'content': '\n'.join(parts)}]
            messages += [{'role': 'assistant', 'content': 'private history'} for _ in range(12)]
            messages += [{'role': 'user', 'content': '¿Cómo estás?'}]
            payload = {'model': 'qwen3.5:4b', 'stream': False, 'messages': messages}
            result = {'model': 'qwen3.5:4b', 'done': True, 'done_reason': 'stop',
                      'message': {'role': 'assistant', 'content': 'Estoy bien.'}}
            with Proxy(('127.0.0.1', 0), 'p' * 40, True, directory, 2, {'conversation'}) as proxy:
                proxy.catalog = {'qwen3.5:4b', 'qwen3.5:9b'}
                proxy.catalog_until = float('inf')
                proxy.windows_compute = WindowsCompute('w' * 40)
                thread = Thread(target=proxy.serve_forever, daemon=True)
                thread.start()
                try:
                    with patch('server_inference_proxy.available_memory', return_value=16 * 1024**3), \
                            patch.object(proxy.windows_compute, 'evaluated', side_effect=[result, None]) as gpu, \
                            patch.object(proxy.opener, 'open', return_value=io.BytesIO(json.dumps(result).encode())) as cpu:
                        for _ in range(2):
                            client = http.client.HTTPConnection('127.0.0.1', proxy.server_port, timeout=5)
                            client.request('POST', '/api/chat', json.dumps(payload), auth)
                            with client.getresponse() as reply:
                                self.assertEqual(reply.status, 200)
                                self.assertEqual(json.load(reply), result)
                            client.close()
                        self.assertEqual(gpu.call_count, 2)
                        request = cpu.call_args.args[0]
                        self.assertEqual(json.loads(request.data)['messages'], messages)
                finally:
                    proxy.shutdown()
                    thread.join(2)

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
