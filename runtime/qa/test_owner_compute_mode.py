import http.client
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from compute_mode import ComputeModeStore
from server_inference_proxy import Proxy, pc_gpu_payload


class Response:
    status = 200

    def __init__(self, value):
        self.body = json.dumps(value).encode()

    def __enter__(self): return self
    def __exit__(self, *_args): return False
    def read(self, _limit): return self.body


class OwnerComputeModeTests(unittest.TestCase):
    def test_mode_is_persistent_closed_and_defaults_to_auto(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'mode.json'
            store = ComputeModeStore(path)
            self.assertEqual(store.get(), 'auto')
            for mode in ('gpu', 'cpu', 'auto'):
                self.assertEqual(store.set(mode), mode)
                self.assertEqual(ComputeModeStore(path).get(), mode)
            with self.assertRaises(ValueError):
                store.set('force')

    def test_gpu_payload_pins_4b_and_removes_server_cpu_override(self):
        request = pc_gpu_payload({'model': 'qwen3.5:9b', 'think': True, 'keep_alive': 0,
                                  'options': {'num_gpu': 0, 'num_ctx': 16384},
                                  'messages': [{'role': 'user', 'content': 'prueba'}]})
        self.assertEqual(request['model'], 'qwen3.5:4b')
        self.assertFalse(request['think'])
        self.assertEqual(request['keep_alive'], '10m')
        self.assertEqual(request['options']['num_ctx'], 4096)
        self.assertNotIn('num_gpu', request)
        self.assertNotIn('num_gpu', request['options'])

    def test_gpu_payload_discards_oversized_old_chat_history(self):
        messages = [{'role': 'system', 'content': 'Identidad y permisos.'}]
        for index in range(16):
            messages.extend([{'role': 'user', 'content': f'Pregunta anterior {index} ' + 'x' * 1500},
                             {'role': 'assistant', 'content': f'Respuesta anterior {index} ' + 'y' * 1500}])
        messages.append({'role': 'user', 'content': '¿Qué tal estás hoy?'})
        request = pc_gpu_payload({'model': 'qwen3.5:4b', 'messages': messages,
                                  'tools': [{'type': 'function', 'function': {'name': 'consulta'}}]})
        self.assertEqual(request['messages'][0], messages[0])
        self.assertEqual(request['messages'][-1], messages[-1])
        self.assertLess(len(json.dumps(request, ensure_ascii=False, separators=(',', ':'))), 12000)
        self.assertIn('tools', request)

    def test_gpu_payload_lets_ollama_judge_token_budget_after_history_compaction(self):
        messages = [{'role': 'system', 'content': 'Base confiable. ' + 's' * 14000},
                    {'role': 'user', 'content': 'Una petición anterior.'},
                    {'role': 'assistant', 'content': 'Respuesta anterior.'},
                    {'role': 'user', 'content': 'Devuelve una explicación en formato JSON.'}]
        request = pc_gpu_payload({'messages': messages, 'format': {'type': 'json'},
                                  'tools': [{'type': 'function', 'function':
                                             {'name': 'consulta', 'description': 't' * 16000}}]})
        self.assertEqual(request['messages'][-1]['content'], messages[-1]['content'])
        self.assertLess(len(json.dumps(request, ensure_ascii=False)), 65536)
        self.assertIn('tools', request)

    def test_gpu_payload_keeps_short_chat_history(self):
        messages = [{'role': 'system', 'content': 'Identidad.'},
                    {'role': 'user', 'content': 'Hola.'},
                    {'role': 'assistant', 'content': 'Hola, Dayve.'},
                    {'role': 'user', 'content': '¿Me escuchas?'}]
        request = pc_gpu_payload({'messages': messages})
        self.assertEqual(request['messages'], messages)

    def test_gpu_payload_uses_existing_light_profile_for_simple_greeting(self):
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            files = {'AGENTS.md': 'Permisos y herramientas.', 'SOUL.md': 'Serena.',
                     'IDENTITY.md': 'Eres Karen.', 'USER.md': 'Usuario: Dayve.'}
            for name, content in files.items():
                (workspace / name).write_text(content, encoding='utf-8')
            system = '\n'.join(files.values())
            request = pc_gpu_payload({'messages': [{'role': 'system', 'content': system},
                                                  {'role': 'user', 'content': '¿Qué tal estás hoy?'}],
                                      'tools': [{'type': 'function', 'function':
                                                 {'name': 'herramienta', 'description': 'z' * 30000}}]},
                                     workspace)
            self.assertEqual(len(request['messages']), 2)
            self.assertNotIn('tools', request)
            self.assertIn('Eres Karen', request['messages'][0]['content'])
            self.assertLess(len(json.dumps(request, ensure_ascii=False)), 12000)

    def test_gpu_light_profile_ignores_long_old_tool_history(self):
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            files = {'AGENTS.md': 'Permisos y herramientas.', 'SOUL.md': 'Serena.',
                     'IDENTITY.md': 'Eres Karen.', 'USER.md': 'Usuario: Dayve.'}
            for name, content in files.items():
                (workspace / name).write_text(content, encoding='utf-8')
            messages = [{'role': 'system', 'content': files['AGENTS.md'] + '\n' + files['SOUL.md']},
                        {'role': 'system', 'content': files['IDENTITY.md'] + '\n' + files['USER.md']}]
            for index in range(5):
                messages.extend([{'role': 'user', 'content': f'Consulta {index} ' + 'x' * 1000},
                                 {'role': 'assistant', 'tool_calls': [{'id': str(index)}]},
                                 {'role': 'tool', 'content': 'resultado ' + 'y' * 1000},
                                 {'role': 'assistant', 'content': 'Resumen previo.'}])
            messages.append({'role': 'user', 'content': '¿Qué tal estás hoy?'})
            request = pc_gpu_payload({'messages': messages,
                                      'tools': [{'type': 'function', 'function':
                                                 {'name': 'tool', 'description': 'z' * 30000}}]},
                                     workspace)
            self.assertEqual(request['messages'][-1]['content'], '¿Qué tal estás hoy?')
            self.assertNotIn('tools', request)
            self.assertLess(len(json.dumps(request, ensure_ascii=False)), 12000)

    def test_gpu_light_profile_handles_quoted_owner_command_in_context_error(self):
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            files = {'AGENTS.md': 'Permisos y herramientas.', 'SOUL.md': 'Serena.',
                     'IDENTITY.md': 'Eres Karen.', 'USER.md': 'Usuario: Dayve.'}
            for name, content in files.items():
                (workspace / name).write_text(content, encoding='utf-8')
            error_text = ('La petición supera el contexto 4096 de Qwen 4B en la RTX. '
                          'No cambié a CPU; usa /karen auto para que CT101 la procese.')
            request = pc_gpu_payload({'messages': [
                {'role': 'system', 'content': files['AGENTS.md'] + '\n' + files['SOUL.md']},
                {'role': 'system', 'content': files['IDENTITY.md'] + '\n' + files['USER.md']},
                {'role': 'user', 'content': 'Me sale este aviso: ' + error_text}],
                'tools': [{'type': 'function', 'function':
                           {'name': 'consulta', 'description': 'z' * 30000}}],
                'format': {'type': 'json'}, 'tool_choice': 'required'}, workspace)
            self.assertNotIn('tools', request)
            self.assertIn('/karen auto', request['messages'][-1]['content'])

    def test_gpu_context_notice_is_compacted_as_text_and_preserves_exact_turn(self):
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            files = {'AGENTS.md': 'Permisos y herramientas.', 'SOUL.md': 'Serena.',
                     'IDENTITY.md': 'Eres Karen.', 'USER.md': 'Usuario: Dayve.'}
            for name, content in files.items():
                (workspace / name).write_text(content, encoding='utf-8')
            system = '\n'.join(files.values())
            notice = ('Ahora esto: La petición supera el contexto 4096 de Qwen 4B en la RTX. '
                      'No cambié a CPU; usa /karen auto para que CT101 la procese.')
            request = pc_gpu_payload({'messages': [{'role': 'system', 'content': system},
                                                  {'role': 'system', 'content': 'Gateway runtime and tools.'},
                                                  {'role': 'user', 'content': notice}],
                                      'tools': [{'type': 'function', 'function':
                                                 {'name': 'consulta', 'description': 'z' * 30000}}]},
                                     workspace)
            self.assertNotIn('tools', request)
            self.assertEqual(request['messages'][-1]['content'], notice)
            self.assertIn('Eres Karen', request['messages'][0]['content'])
            self.assertLess(len(json.dumps(request, ensure_ascii=False)), 12000)

    def test_context_notice_with_action_request_keeps_operational_tools(self):
        notice = ('La petición supera el contexto 4096 de Qwen 4B en la RTX. '
                  'No cambié a CPU; ejecuta una comprobación.')
        tools = [{'type': 'function', 'function': {'name': 'consulta'}}]
        request = pc_gpu_payload({'messages': [{'role': 'system', 'content': 'Identidad y permisos.'},
                                              {'role': 'user', 'content': notice}],
                                  'tools': tools})
        self.assertEqual(request['tools'], tools)
        self.assertEqual(request['messages'][-1]['content'], notice)

    def test_gpu_mode_uses_configured_pc_endpoint(self):
        result = {'model': 'qwen3.5:4b', 'done': True, 'done_reason': 'stop',
                  'message': {'role': 'assistant', 'content': 'Resultado.'},
                  'load_duration': 1_000_000, 'prompt_eval_duration': 2_000_000,
                  'eval_duration': 3_000_000, 'eval_count': 3}
        with TemporaryDirectory() as directory, Proxy(
                ('127.0.0.1', 0), 'p' * 40, compute_mode_path=Path(directory) / 'mode.json',
                pc_ollama_url='http://192.168.100.184:11434') as proxy:
            proxy.compute_mode.set('gpu')
            thread = Thread(target=proxy.serve_forever, daemon=True)
            thread.start()
            try:
                with patch.object(proxy.opener, 'open', return_value=Response(result)) as upstream, \
                        patch('builtins.print'):
                    client = http.client.HTTPConnection('127.0.0.1', proxy.server_port, timeout=3)
                    try:
                        client.request('POST', '/api/chat', json.dumps({'model': 'qwen3.5:9b',
                            'stream': False, 'options': {'num_gpu': 0},
                            'messages': [{'role': 'user', 'content': 'Analiza el dato.'}]}),
                            {'Authorization': 'Bearer ' + 'p' * 40})
                        with client.getresponse() as response:
                            self.assertEqual(response.status, 200)
                            self.assertEqual(json.load(response), result)
                    finally:
                        client.close()
                    upstream.assert_called_once()
                    request = upstream.call_args.args[0]
                    self.assertEqual(request.full_url, 'http://192.168.100.184:11434/api/chat')
                    sent = json.loads(request.data)
                    self.assertEqual(sent['model'], 'qwen3.5:4b')
                    self.assertFalse(sent['think'])
                    self.assertEqual(sent['keep_alive'], '10m')
                    self.assertNotIn('num_gpu', sent['options'])
            finally:
                proxy.shutdown()
                thread.join(2)

    def test_gpu_failure_is_explicit_and_never_calls_ct101_ollama(self):
        with TemporaryDirectory() as directory, Proxy(
                ('127.0.0.1', 0), 'p' * 40, compute_mode_path=Path(directory) / 'mode.json') as proxy:
            proxy.compute_mode.set('gpu')
            thread = Thread(target=proxy.serve_forever, daemon=True)
            thread.start()
            try:
                with patch.object(proxy.opener, 'open', side_effect=OSError('unavailable')) as upstream, \
                        patch('builtins.print'):
                    client = http.client.HTTPConnection('127.0.0.1', proxy.server_port, timeout=3)
                    try:
                        client.request('POST', '/api/chat', json.dumps({'model': 'qwen3.5:4b',
                            'stream': False, 'messages': [{'role': 'user', 'content': 'consulta'}]}),
                            {'Authorization': 'Bearer ' + 'p' * 40})
                        with client.getresponse() as response:
                            self.assertEqual(response.status, 200)
                            self.assertIn('No pude conectar', json.load(response)['message']['content'])
                    finally:
                        client.close()
                    upstream.assert_called_once()
                    self.assertEqual(upstream.call_args.args[0].full_url,
                                     'http://192.168.100.184:11434/api/chat')
            finally:
                proxy.shutdown()
                thread.join(2)

    def test_auto_and_cpu_keep_the_local_num_gpu_zero_route(self):
        result = {'model': 'qwen3.5:9b', 'done': True, 'done_reason': 'stop',
                  'message': {'role': 'assistant', 'content': 'Local.'}}
        for mode in ('auto', 'cpu'):
            with self.subTest(mode=mode), TemporaryDirectory() as directory, Proxy(
                    ('127.0.0.1', 0), 'p' * 40, compute_mode_path=Path(directory) / 'mode.json') as proxy:
                proxy.compute_mode.set(mode)
                proxy.catalog = {'qwen3.5:9b', 'qwen3.5:4b', 'qwen3.5:2b'}
                proxy.catalog_until = float('inf')
                thread = Thread(target=proxy.serve_forever, daemon=True)
                thread.start()
                try:
                    with patch.object(proxy.opener, 'open', return_value=Response(result)) as upstream, \
                            patch('builtins.print'):
                        client = http.client.HTTPConnection('127.0.0.1', proxy.server_port, timeout=3)
                        try:
                            client.request('POST', '/api/chat', json.dumps({'model': 'qwen3.5:9b',
                                'stream': False, 'messages': [{'role': 'user',
                                'content': 'Analiza este problema técnico.'}]}),
                                {'Authorization': 'Bearer ' + 'p' * 40})
                            with client.getresponse() as response:
                                self.assertEqual(response.status, 200)
                                json.load(response)
                        finally:
                            client.close()
                        request = upstream.call_args.args[0]
                        self.assertEqual(request.full_url, 'http://127.0.0.1:11434/api/chat')
                        self.assertEqual(json.loads(request.data)['options']['num_gpu'], 0)
                finally:
                    proxy.shutdown()
                    thread.join(2)


if __name__ == '__main__':
    unittest.main()
