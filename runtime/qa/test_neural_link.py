import io
import json
from pathlib import Path
import sys
import threading
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'neural_chat'), str(ROOT / 'neural_chat/server')]
import install  # noqa: E402
import link  # noqa: E402

TOOLS = [{'function': {'name': 'exec', 'parameters': {'properties': {'command': {'type': 'string'}, 'timeout': {'type': 'integer'}}}}}]
CALL = '<tool_call>\n<function=exec>\n<parameter=command>\n5\n</parameter>\n<parameter=timeout>\n5\n</parameter>\n</function>\n</tool_call>'
PAYLOAD = {'model': link.OLLAMA_MODEL, 'messages': [{'role': 'user', 'content': 'hola'}], 'tools': TOOLS}


class ReplyTests(unittest.TestCase):
    def test_tool_call_keeps_declared_types(self):
        said, calls = link.parse_reply('Miro.\n\n' + CALL, TOOLS)
        self.assertEqual((said, calls[0]['function']), ('Miro.', {'name': 'exec', 'arguments': {'command': '5', 'timeout': 5}}))

    def test_doubtful_tool_calls_go_to_ollama(self):
        for text, tools in ((CALL[:-20], TOOLS), (CALL, [])):
            with self.assertRaises(link.Decline):
                link.parse_reply(text, tools)

    def test_images_and_special_requests_go_to_ollama(self):
        for extra in ({'think': True}, {'model': 'otro'}, {'messages': [{'role': 'user', 'content': '', 'images': ['x']}]}):
            with self.assertRaises(link.Decline):
                link.rendered({**PAYLOAD, **extra})


class RendererTests(unittest.TestCase):
    def test_it_trusts_itself_only_after_matching_ollama(self):
        payload = {'model': link.OLLAMA_MODEL, 'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': 'hola'}]}
        good = link.Renderer().write(payload)
        renderer = link.Renderer()
        with mock.patch.object(link, 'rendered', return_value=good) as ollama:
            renderer.text(payload), renderer.text(payload)
            self.assertEqual(ollama.call_count, 1)
            renderer.text({**payload, 'tools': TOOLS})      # unknown tools are asked again
            self.assertEqual(ollama.call_count, 2)
        with mock.patch.object(link, 'rendered', return_value=good + ' ') as ollama:
            renderer = link.Renderer()
            renderer.text(payload), renderer.text(payload)
            self.assertEqual(ollama.call_count, 2)

    def test_unknown_shapes_go_to_ollama(self):
        self.assertIn('boolean', link.grammar({'type': 'object', 'properties': {'a': {'type': 'boolean'}}}))
        for shape in ('json', {'type': 'number'}, {'anyOf': []}):
            with self.assertRaises(link.Decline):
                link.grammar(shape)


class FakeEngine:
    def __init__(self, text='¡Hola!', fail=False):
        self.cancel, self.name, self.text, self.fail = threading.Event(), None, text, fail

    def complete(self, name, prompt, options, rules=None):
        self.name = name
        if self.fail:
            raise RuntimeError('sin memoria')
        yield {'t': 'model'}
        yield {'t': 'token', 'text': self.text, 'a': '', 'n': 1}
        yield {'t': 'done', 'reason': 'stop', 'tokens': 1, 'prompt': 3, 'seconds': 1}

    def unload(self):
        self.name = None


class FakeProcess:
    def __init__(self, *events):
        self.stdout, self.sent = [json.dumps(event).encode() + b'\n' for event in events], []
        self.stdin = mock.Mock(write=self.sent.append)

    def wait(self, timeout):
        return 0


class TurnTests(unittest.TestCase):
    def run_turn(self, engine, *events):
        process = FakeProcess(*events)
        with mock.patch.multiple(link, rendered=mock.Mock(return_value='x'), OLLAMA_MODEL=link.OLLAMA_MODEL, free_gpu=mock.Mock(), give_back=mock.Mock()):
            out = list(link.ServerTurn(engine, lambda *a, **k: process).chat('hola', 'agent:main:prueba'))
        return out, [json.loads(line) for line in process.sent]

    def test_turn_is_calculated_here_and_the_server_has_the_last_word(self):
        engine = FakeEngine()
        out, sent = self.run_turn(engine, {'t': 'infer', 'id': '1', 'payload': PAYLOAD}, {'t': 'final', 'text': '¡Hola, Dayver!'})
        self.assertEqual(sent[0], {'text': 'hola', 'session': 'agent:main:prueba'})
        self.assertEqual(sent[1]['reply']['message']['content'], '¡Hola!')
        final = next(event for event in out if event['t'] == 'final')
        self.assertEqual((final['text'], final['observed'], final['missed']), ('¡Hola, Dayver!', 1, ''))
        self.assertIsNone(engine.name)      # the GPU goes back to Ollama

    def test_a_copy_left_by_the_local_chat_does_not_skip_the_handover(self):
        engine = FakeEngine()
        engine.name = link.MODEL
        next(link.ServerTurn(engine).chat('hola', 'agent:main:prueba'))      # before asking her anything
        self.assertIsNone(engine.name)

    def test_engine_failure_returns_the_turn_to_ollama(self):
        with mock.patch('sys.stdout', io.StringIO()):
            out, sent = self.run_turn(FakeEngine(fail=True), {'t': 'infer', 'id': '1', 'payload': PAYLOAD}, {'t': 'final', 'text': 'Hola'})
        self.assertIsNone(sent[1]['reply'])
        self.assertEqual(next(event for event in out if event['t'] == 'final')['observed'], 0)

    def test_server_error_is_explained(self):
        with self.assertRaisesRegex(RuntimeError, 'otro mensaje'):
            self.run_turn(FakeEngine(), {'t': 'error', 'error': 'ocupada'})
        with self.assertRaisesRegex(RuntimeError, 'conectar'):
            self.run_turn(FakeEngine())


class InstallTests(unittest.TestCase):
    def test_patch_is_repeatable_and_reversible(self):
        source = install.IMPORT + 'def f():\n' + install.ANCHOR + '            headers={})\n' + install.WEB_ANCHOR + '            headers={})\n'
        once = install.patched(source)
        self.assertEqual(install.patched(once), once)
        self.assertEqual(install.unpatched(once), source)
        with self.assertRaises(ValueError):
            install.patched('otra cosa')


if __name__ == '__main__':
    unittest.main()
