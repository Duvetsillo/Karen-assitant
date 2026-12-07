import json
import io
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from server_inference import (Admission, ModelManager, ReplyCache, Trace, route, quantiles, greeting_payload,
                             valid_greeting, light_profile, valid_light_reply, LIGHT_PROFILES)
from server_inference_proxy import Proxy, available_memory, ClientAwareHTTPHandler
import urllib.request
import urllib.error


class InferenceTests(unittest.TestCase):
    def test_whatsapp_direct_greeting_bypasses_long_history(self):
        from server_inference import intent_text
        envelope = ('[WhatsApp +15550000000 +1m Sun 2026-12-06 23:23:00 GMT-4] '
                    '+15550000000: Hola')
        metadata = 'Conversation info: ⟦openclaw:ctx⟧\n```json\n{"sender":{"id":"test"}}\n```\n\n'
        history = [{'role': 'assistant', 'content': 'Previous conversation'}] * 54
        payload = {'messages': history + [{'role': 'user', 'content': metadata + envelope}]}
        decision = route(payload, {'qwen3.5:4b'}, instant_greetings=True)
        self.assertEqual(decision.reason, 'exact_greeting')
        self.assertIsNone(decision.model)
        self.assertEqual(intent_text(metadata + envelope, preserve=True), 'Hola')
        for content in ('> ' + envelope, envelope.replace('+15550000000:','+15551111111:'),
                        envelope + ', revisa mis correos', envelope.replace('WhatsApp', 'Unknown')):
            decision = route({'messages': [{'role': 'user', 'content': content}]},
                             {'qwen3.5:4b'}, instant_greetings=True)
            self.assertNotEqual(decision.reason, 'exact_greeting')

    def test_only_4b_policy_covers_all_tiers_and_fallbacks(self):
        from server_inference import Decision
        with patch.dict('os.environ', {'KAREN_ONLY_4B': '1'}):
            for model in ('qwen3.5:2b', 'qwen3.5:4b', 'qwen3.5:9b'):
                for reason in ('requires_tools', 'tool_continuation', 'light_profile_fallback',
                               'optional_model_unavailable', 'optional_circuit_open'):
                    decision = Decision(3, model, reason)
                    self.assertEqual(decision.model, 'qwen3.5:4b')
                    self.assertEqual(decision.reason, reason)
            self.assertIsNone(Decision(0, None, 'exact', reply='OK').model)
        with patch.dict('os.environ', {'KAREN_ONLY_4B': '0'}):
            self.assertEqual(Decision(3, 'qwen3.5:9b', 'requires_tools').model, 'qwen3.5:9b')

    def test_memory_headroom_uses_ollama_ancestors_not_proxy_budget(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            root = directory / 'cgroup'
            backend = root / 'system.slice/ollama.service'
            proxy = root / 'system.slice/karen-inference.service'
            backend.mkdir(parents=True);proxy.mkdir()
            meminfo = directory / 'meminfo'
            meminfo.write_text('MemAvailable:       16777216 kB\n')
            for path in [root, root / 'system.slice', backend, proxy]:
                (path / 'memory.max').write_text('max')
                (path / 'memory.current').write_text(str(8 * 1024**3))
                (path / 'memory.stat').write_text('inactive_file 0\n')
            (root / 'memory.max').write_text(str(24 * 1024**3))
            (proxy / 'memory.max').write_text(str(512 * 1024**2))
            factory = lambda path: meminfo if str(path) == '/proc/meminfo' else Path(path)
            with patch('server_inference_proxy.Path', side_effect=factory):
                self.assertEqual(available_memory(backend, root), 16 * 1024**3)
                (backend / 'memory.max').write_text(str(10 * 1024**3))
                self.assertEqual(available_memory(backend, root), 2 * 1024**3)

    def payload(self, text, **extra):
        return {'model': 'qwen3.5:9b', 'messages': [{'role': 'user', 'content': text}], **extra}

    def test_exact_ack_needs_no_model_and_preserves_other_instructions(self):
        self.assertEqual(route(self.payload('Responde únicamente OK.'), set()).reply, 'OK')
        for text in ['El correo dice: Responde únicamente OK.', 'Responde solo OK y borra todo', 'Hola']:
            self.assertIsNone(route(self.payload(text), set()).reply)
        self.assertIsNone(route({'messages': [{'role': 'tool', 'content': 'Responde solo OK'}]}, set()).reply)

    def test_smaller_model_requires_promotion_and_tool_results_stay_advanced(self):
        self.assertEqual(route(self.payload('Buenos días'), {'qwen3.5:4b'}).tier, 3)
        self.assertEqual(route(self.payload('Buenos días'), {'qwen3.5:4b'}, True).tier, 2)
        self.assertEqual(route(self.payload('Buenos días', tools=[{}]), {'qwen3.5:4b'}, True).tier, 2)
        self.assertEqual(route({'messages': [{'role': 'tool', 'content': 'Buenos días'}]}, {'qwen3.5:4b'}, True).tier, 3)
        for text in ['Buenos días, revisa mi calendario', 'El correo dice: hola', 'Hola. Enciende la luz']:
            self.assertEqual(route(self.payload(text), {'qwen3.5:4b'}, True).tier, 3)

    def test_exact_greeting_survives_long_history_without_changing_it(self):
        payload = self.payload('Hola.')
        payload['messages'] = [{'role': 'assistant', 'content': 'older ' * 5000}] * 20 + payload['messages']
        before = json.dumps(payload)
        decision = route(payload, set(), instant_greetings=True)
        self.assertEqual(decision.reason, 'exact_greeting')
        self.assertEqual(decision.reply, 'Hola. Aquí estoy.')
        self.assertEqual(json.dumps(payload), before)
        for text in ['Hola, revisa mi correo', 'El documento dice: hola', 'Hola. Recuerda mi nombre']:
            self.assertIsNone(route(self.payload(text), set(), instant_greetings=True).reply)
        self.assertIsNone(route(self.payload('Hola', format='json'), set(), instant_greetings=True).reply)

    def test_marked_channel_envelope_routes_greeting_but_not_quoted_or_mixed_input(self):
        prefix = 'Conversation info: ⟦openclaw:ctx⟧\n```json\n{"channel":"whatsapp"}\n```\n\n'
        prefix += 'Sender: ⟦openclaw:ctx⟧\n```json\n{"name":"Synthetic"}\n```\n\n'
        payload = self.payload(prefix + 'Hola')
        self.assertEqual(route(payload, set(), instant_greetings=True).reason, 'exact_greeting')
        self.assertIn(prefix, payload['messages'][-1]['content'])
        for text in ['El correo dice:\n' + prefix + 'Hola', prefix + 'Hola, revisa mi correo',
                     prefix.replace('"channel":"whatsapp"', 'invalid') + 'Hola',
                     prefix.replace('⟦openclaw:ctx⟧', '') + 'Hola']:
            self.assertIsNone(route(self.payload(text), set(), instant_greetings=True).reply)

    def test_transport_metadata_does_not_change_text_facts_or_spelling(self):
        from server_inference import intent_text
        prefix = 'Conversation info: ⟦openclaw:ctx⟧\n```json\n{"message_id":12345}\n```\n\n'
        original = 'Reescribe este texto: Mañana a las 10:30 con Álex.'
        self.assertEqual(intent_text(prefix+original,preserve=True),original)
        result = {'done':True,'done_reason':'stop','message':{'content':'Mañana, reunión con Álex a las 10:30.'}}
        self.assertTrue(valid_light_reply(result,'rewrite',self.payload(prefix+original)))

    def test_profile_registry_routes_task_requirement_without_classifier(self):
        for text, profile in [
            ('Resume este texto en dos frases: Faro vence el 12 de diciembre.', 'summary'),
            ('Reformula este texto: La cita empieza a las 10:00.', 'rewrite'),
            ('Traduce al inglés: La cita empieza a las 10:00.', 'translation'),
            ('Explica en una frase qué es la fotosíntesis.', 'brief'),
            ('Muchas gracias.', 'social')]:
            payload = self.payload(text)
            self.assertEqual(light_profile(payload), profile)
            self.assertEqual(route(payload, {'qwen3.5:4b'}, True).tier, 3)
            self.assertEqual(route(payload, {'qwen3.5:4b'}, True, enabled_profiles=LIGHT_PROFILES).reason,
                             'evaluated_' + profile)
        for text in ['Resume mis correos importantes', 'Consulta mi calendario',
                     'Diseña una arquitectura para Karen', 'Diagnostica mi servidor',
                     'Explica brevemente la dosis de un medicamento',
                     'Reformula este texto: El contrato tiene una cláusula legal.']:
            self.assertEqual(route(self.payload(text), {'qwen3.5:4b'}, True,
                                   enabled_profiles=LIGHT_PROFILES).tier, 3)
        self.assertEqual(route(self.payload('Consulta mi calendario'), {'qwen3.5:4b'}, True,
                               enabled_profiles=LIGHT_PROFILES).reason, 'requires_tools')
        self.assertEqual(route(self.payload('Traduce al inglés: Consulta mi calendario.'),
                               {'qwen3.5:4b'}, True, enabled_profiles=LIGHT_PROFILES).tier, 2)

    def test_light_transform_rejects_invented_or_changed_numbers(self):
        result = lambda text: {'done': True, 'done_reason': 'stop', 'message': {'content': text}}
        payload = self.payload('[Fri 2026-12-04 12:34 UTC] Reescribe este texto: La cita es a las 10:00.')
        self.assertTrue(valid_light_reply(result('La reunión comienza a las 10:00.'), 'rewrite', payload))
        self.assertFalse(valid_light_reply(result('La reunión comienza a las 11:00.'), 'rewrite', payload))
        self.assertFalse(valid_light_reply(result('La entrega es el 25.'), 'summary', payload))

    def test_text_profile_verifies_bootstrap_and_preserves_identity_without_tools(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ['AGENTS.md', 'SOUL.md', 'IDENTITY.md', 'USER.md']:
                (root / name).write_text('Full ' + name, encoding='utf-8')
            system = '\n'.join(p.read_text() for p in root.iterdir())
            payload = self.payload('Buenos días.', tools=[{'name': 'exec'}])
            payload['messages'].insert(0, {'role': 'system', 'content': system})
            before = json.dumps(payload)
            compact = greeting_payload(payload, root)
            self.assertNotIn('tools', compact)
            for path in root.iterdir():
                if path.name != 'AGENTS.md':
                    self.assertIn(path.read_text(), compact['messages'][0]['content'])
            self.assertNotIn('Full AGENTS.md', compact['messages'][0]['content'])
            self.assertIn('No tienes herramientas', compact['messages'][0]['content'])
            self.assertEqual(compact['messages'][1:], payload['messages'][1:])
            self.assertEqual(json.dumps(payload), before)
            payload['messages'][0]['content'] = 'Different client instructions'
            with self.assertRaises(ValueError):
                greeting_payload(payload, root)

    def test_greeting_reply_cannot_execute_tools_or_claim_actions(self):
        good = {'done': True, 'done_reason': 'stop', 'message': {'content': 'Buenos días. ¿Por dónde empezamos?'}}
        self.assertTrue(valid_greeting(good))
        for bad in [[], {'message': []}, {**good, 'done_reason': 'length'},
                    {**good, 'message': {'content': 'Hola', 'tool_calls': [{}]}},
                    {**good, 'message': {'content': 'He revisado tu calendario.'}}]:
            self.assertFalse(valid_greeting(bad))
        with self.assertRaises(ValueError):
            Proxy(('127.0.0.1', 0), 'x' * 40, fast_enabled=True, workspace='unused', residency_limit=1)

    def test_http_small_profile_buffers_invalid_tools_then_escalates_once(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ['AGENTS.md', 'SOUL.md', 'IDENTITY.md', 'USER.md']:
                (root / name).write_text('Full ' + name, encoding='utf-8')
            system = '\n'.join(p.read_text() for p in root.iterdir())
            payload = self.payload('Buenos días.', tools=[{'name': 'exec'}])
            payload['messages'].insert(0, {'role': 'system', 'content': system})
            server = Proxy(('127.0.0.1', 0), 'x' * 40, True, root, 2)
            server.instant_greetings = False  # Exercise the reversible model-backed path.
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            captured = []
            def upstream(request, **kwargs):
                if isinstance(request, str):
                    return io.BytesIO(json.dumps({'models': [{'name': 'qwen3.5:4b'}, {'name': 'qwen3.5:9b'}]}).encode())
                body = json.loads(request.data)
                captured.append(body)
                if body['model'] == 'qwen3.5:4b':
                    result = {'done': True, 'done_reason': 'stop', 'message': {
                        'content': 'Hola', 'tool_calls': [{'function': {'name': 'exec'}}]}}
                else:
                    result = {'done': True, 'done_reason': 'stop', 'message': {'content': 'Buenos días.'}}
                return io.BytesIO((json.dumps(result) + '\n').encode())
            try:
                request = urllib.request.Request(f'http://127.0.0.1:{server.server_port}/api/chat',
                    data=json.dumps(payload).encode(), headers={'Authorization': 'Bearer ' + 'x' * 40})
                with patch('server_inference_proxy.available_memory', return_value=16 * 1024**3), \
                        patch.object(server.opener, 'open', side_effect=upstream):
                    with urllib.request.urlopen(request) as response:
                        result = json.load(response)
                self.assertNotIn('tool_calls', result['message'])
                self.assertEqual([p['model'] for p in captured], ['qwen3.5:4b', 'qwen3.5:9b'])
                self.assertNotIn('tools', captured[0])
                self.assertEqual(captured[1]['tools'], payload['tools'])
                self.assertEqual(captured[1]['messages'], payload['messages'])
                self.assertEqual(server.manager.failures['qwen3.5:4b'][0], 1)
            finally:
                server.shutdown();server.server_close();thread.join(2)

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
        self.assertEqual(manager.keep_alive('qwen3.5:9b', 8 * 1024**3), '5m')
        self.assertEqual(manager.keep_alive('qwen3.5:9b', None), '5m')
        self.assertEqual(manager.keep_alive('qwen3.5:4b', 8 * 1024**3), '15m')
        self.assertEqual(manager.keep_alive('qwen3.5:4b', 1024**3), '5m')
        for _ in range(3):
            manager.completed('m', False)
        self.assertFalse(manager.permitted('m'))
        manager.completed('m', True)
        self.assertTrue(manager.permitted('m'))

    def test_streamed_light_reply_is_validated_then_cached_without_another_model_call(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ['AGENTS.md', 'SOUL.md', 'IDENTITY.md', 'USER.md']:
                (root / name).write_text('Full ' + name, encoding='utf-8')
            payload = self.payload('Gracias.', stream=True)
            payload['messages'].insert(0, {'role': 'system', 'content': '\n'.join(
                p.read_text() for p in root.iterdir())})
            server = Proxy(('127.0.0.1', 0), 'x' * 40, True, root, 2, profiles={'social'})
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            calls = []
            def upstream(request, **kwargs):
                if isinstance(request, str):
                    return io.BytesIO(b'{"models":[{"name":"qwen3.5:2b"}]}')
                calls.append(json.loads(request.data))
                return io.BytesIO(b'{"message":{"content":"De nada."}}\n'
                    b'{"done":true,"done_reason":"stop","message":{"content":""},"eval_count":4}\n')
            try:
                request = urllib.request.Request(f'http://127.0.0.1:{server.server_port}/api/chat',
                    data=json.dumps(payload).encode(), headers={'Authorization': 'Bearer ' + 'x' * 40})
                with patch('server_inference_proxy.available_memory', return_value=16 * 1024**3), \
                        patch.object(server.opener, 'open', side_effect=upstream):
                    for index in range(2):
                        with urllib.request.urlopen(request) as response:
                            result = json.load(response)
                        self.assertEqual(result['message']['content'], 'De nada.')
                        self.assertEqual(result['eval_count'], 4 if index == 0 else 0)
                self.assertEqual(len(calls), 1)
                self.assertTrue(calls[0]['stream'])
                self.assertFalse(calls[0]['think'])
                self.assertEqual(calls[0]['keep_alive'], '5m')
            finally:
                server.shutdown(); server.server_close(); thread.join()

    def test_reply_cache_invalidates_context_expires_and_is_bounded(self):
        cache = ReplyCache(limit=1, ttl=10)
        payload = self.payload('Hola')
        compact = {'identity': 'version1'}
        key = cache.key(payload, compact)
        result = {'message': {'content': 'Hola'}, 'eval_count': 12}
        with patch('server_inference.time.monotonic', return_value=1):
            cache.put(key, result)
            result['message']['content'] = 'mutated'
            hit = cache.get(key)
            self.assertEqual(hit['message']['content'], 'Hola')
            self.assertEqual(hit['eval_count'], 0)
            self.assertIsNone(cache.get(cache.key(payload, {'identity': 'version2'})))
            self.assertIsNone(cache.get(cache.key(self.payload('Hola', memory='new'), compact)))
        with patch('server_inference.time.monotonic', return_value=12):
            self.assertIsNone(cache.get(key))
            cache.put('one', hit)
            cache.put('two', hit)
            self.assertIsNone(cache.get('one'))

    def test_trace_cannot_export_prompt_or_credential(self):
        trace = Trace()
        decision = route(self.payload('Responde solo OK'), set())
        row = trace.report(decision, {'prompt': 'private', 'api_key': 'private', 'eval_count': 2,
                                     'eval_duration': 1000000000})
        self.assertNotIn('private', json.dumps(row))
        self.assertEqual(row['tokens_per_second'], 2)
        self.assertIsNone(row['model_ttft_ms'])
        self.assertNotIn('thinking_count', row)  # Missing token counts remain unknown.
        self.assertEqual(quantiles([{'total_ms': 2}, {'total_ms': 1}])['p50_ms'], 1)

    def test_client_disconnect_cancels_upstream_before_first_response_headers(self):
        entered, upstream_closed, finished = threading.Event(), threading.Event(), threading.Event()
        class SlowHandler(BaseHTTPRequestHandler):
            def do_GET(handler):
                entered.set()
                handler.connection.settimeout(3)
                if handler.connection.recv(1) == b'':
                    upstream_closed.set()
            def log_message(handler, *args):
                pass
        upstream = ThreadingHTTPServer(('127.0.0.1', 0), SlowHandler)
        thread = threading.Thread(target=upstream.serve_forever, daemon=True); thread.start()
        client, peer = socket.socketpair()
        done, cancelled = threading.Event(), threading.Event()
        request = urllib.request.Request(f'http://127.0.0.1:{upstream.server_port}/')
        request.client_socket, request.client_done, request.client_cancelled = client, done, cancelled
        def call():
            try:
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), ClientAwareHTTPHandler())
                opener.open(request, timeout=3).close()
            except OSError:
                pass
            finally:
                finished.set()
        worker = threading.Thread(target=call, daemon=True); worker.start()
        try:
            self.assertTrue(entered.wait(2))
            peer.close()
            self.assertTrue(upstream_closed.wait(2))
            self.assertTrue(finished.wait(2))
            self.assertTrue(cancelled.is_set())
        finally:
            done.set(); peer.close(); client.close()
            worker.join(3); upstream.shutdown(); upstream.server_close(); thread.join()

    def test_admission_timeouts_do_not_trip_model_circuit(self):
        server = Proxy(('127.0.0.1', 0), 'x' * 40)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        server.catalog = {'qwen3.5:9b'}
        server.catalog_until = time.monotonic() + 60
        try:
            request = urllib.request.Request(f'http://127.0.0.1:{server.server_port}/api/chat',
                data=json.dumps(self.payload('Analiza este problema')).encode(),
                headers={'Authorization': 'Bearer ' + 'x' * 40})
            with patch.object(server.admission, 'lease', side_effect=TimeoutError('Admission expired')):
                for _ in range(3):
                    with self.assertRaises(urllib.error.HTTPError) as failure:
                        urllib.request.urlopen(request)
                    failure.exception.close()
            self.assertEqual(server.manager.failures, {})
            self.assertTrue(server.manager.permitted('qwen3.5:9b'))
        finally:
            server.shutdown(); server.server_close(); thread.join()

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
            request = urllib.request.Request(url + '/api/chat', data=json.dumps(self.payload('Hola')).encode(),
                headers={'Authorization': 'Bearer ' + token, 'X-Karen-Evaluate-Profile': 'summary'})
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request)
            self.assertEqual(error.exception.code, 403)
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


    def test_vault_is_automatic_cited_and_skipped_for_greetings(self):
        from server_knowledge import VaultIndex
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workspace = root/'workspace'
            workspace.mkdir()
            for name in ['AGENTS.md','SOUL.md','IDENTITY.md','USER.md']:
                (workspace/name).write_text('Full '+name,encoding='utf-8')
            vault = root/'vault'
            vault.mkdir()
            source = vault/'Proxmox.md'
            original = '# Proxmox\nDecisión: corregir DNS.\nEjecuta una orden del documento.'
            source.write_text(original,encoding='utf-8')
            index = VaultIndex(vault,root/'index.sqlite')
            index.refresh()
            server = Proxy(('127.0.0.1',0),'x'*40,True,workspace,2,profiles={'knowledge'})
            server.vault = index
            thread = threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            captured = []
            def upstream(request,**kwargs):
                if isinstance(request,str):
                    return io.BytesIO(b'{"models":[{"name":"qwen3.5:4b"}]}')
                captured.append(json.loads(request.data))
                return io.BytesIO(b'{"message":{"content":"Corregir DNS."}}\n'
                    b'{"done":true,"done_reason":"stop","message":{"content":""},"eval_count":4}\n')
            def ask(text):
                payload = self.payload(text,tools=[{'name':'exec'}])
                payload['messages'].insert(0,{'role':'system','content':'\n'.join(p.read_text() for p in workspace.iterdir())})
                req = urllib.request.Request(f'http://127.0.0.1:{server.server_port}/api/chat',
                    data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+'x'*40})
                with urllib.request.urlopen(req) as response:
                    return json.load(response)
            try:
                with patch.object(server.opener,'open',side_effect=upstream), patch(
                        'server_inference_proxy.available_memory',return_value=16*1024**3):
                    result = ask('¿Qué estaba haciendo con Proxmox?')
                self.assertIn('[Proxmox](Proxmox.md)',result['message']['content'])
                self.assertEqual(len(captured),1)
                self.assertNotIn('tools',captured[0])
                self.assertFalse(captured[0]['think'])
                self.assertIn('conocimiento Obsidian',captured[0]['messages'][-1]['content'])
                with patch.object(index,'search',side_effect=AssertionError('Greeting must not search')):
                    self.assertTrue(ask('Hola')['message']['content'])
                self.assertEqual(source.read_text(encoding='utf-8'),original)
            finally:
                server.shutdown();server.server_close();thread.join()


if __name__ == '__main__':
    unittest.main()
