"""Real Karen: her server prepares each turn and this computer calculates it.

A message travels over SSH to a small helper in CT101 (server/turno.mjs), which
hands it to the same gateway WhatsApp uses. While that turn lasts, her inference
proxy offers the calculation back over the same channel. No port is opened, and
whatever this side declines is answered by Ollama as always.
"""
import json
import os
import queue
import re
import subprocess
import threading
import time
import urllib.request
import uuid

SSH = ('ssh', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=8',
       '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=2', 'karen-local', 'pct', 'exec', '101', '--',
       'runuser', '-u', 'karen', '--', '/opt/karen-node/bin/node', '/opt/karen-plugins/neuronal/turno.mjs')
OLLAMA = 'http://127.0.0.1:11434'
MODEL = 'karen-4b'
OLLAMA_MODEL = 'qwen3.5:4b'
SESSION = os.environ.get('KAREN_NEURAL_SESSION', 'agent:main:main')     # WhatsApp, the pet and the home panel share it
TURN_SECONDS = 300
ERRORS = {'ocupada': 'Karen ya está con otro mensaje de este chat.', 'tiempo': 'Karen tardó demasiado en contestar.',
          'sin respuesta': 'Karen terminó sin escribir una respuesta.', 'canal': 'No pude hablar con Karen en el servidor.'}
CALL = re.compile(r'<tool_call>\s*<function=([^>\s]+)>(.*?)</function>\s*</tool_call>', re.S)
PARAMETER = re.compile(r'<parameter=([^>\s]+)>\n?(.*?)\n?</parameter>', re.S)


class Decline(Exception):
    """This engine cannot do it faithfully: Ollama answers instead."""


def post(path, body, timeout=60):
    request = urllib.request.Request(OLLAMA + path, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=timeout) as response:
        return json.load(response)


def rendered(payload):
    """The exact text Ollama would feed the model, tools included."""
    check(payload)
    value = post('/api/chat', {**payload, 'stream': False, '_debug_render_only': True})
    text = (value.get('_debug_info') or {}).get('rendered_template')
    if not isinstance(text, str) or not text:
        raise Decline('Ollama no dio el texto de entrada')
    return text


def plain(value):
    """JSON as Go writes it, which is what Ollama shows the model."""
    text = json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    for sign, code in (('<', '\\u003c'), ('>', '\\u003e'), ('&', '\\u0026'), ('\u2028', '\\u2028'), ('\u2029', '\\u2029')):
        text = text.replace(sign, code)
    return text


class Renderer:
    """Writes the same text as Ollama without waking its model between two calls of a turn.

    The first call of every turn is compared with Ollama's own text. If they ever
    differ, Ollama's is used for the whole turn.
    """
    def __init__(self):
        self.trusted, self.tools, self.frame = False, {}, None

    def learn(self, payload, text):
        tools = payload.get('tools') or []
        if tools:
            before, _, rest = text.partition('<tools>\n')
            block, _, after = rest.partition('\n</tools>')
            lines = block.split('\n')
            if len(lines) != len(tools):
                return
            self.tools = {plain(tool): line for tool, line in zip(tools, lines)}
            self.frame = before, after.partition('</IMPORTANT>')[0] + '</IMPORTANT>'
        self.trusted = self.write(payload) == text

    def write(self, payload):
        """None when something has not been seen before."""
        messages, tools, text = payload['messages'], payload.get('tools') or [], ''
        if messages[-1]['role'] == 'assistant':
            return None
        system = messages[0]['content'].strip() if messages and messages[0]['role'] == 'system' else ''
        if tools:
            lines = [self.tools.get(plain(tool)) for tool in tools]
            if not self.frame or None in lines:
                return None
            text = self.frame[0] + '<tools>\n' + '\n'.join(lines) + '\n</tools>' + self.frame[1]
            text += ('\n\n' + system if system else '') + '<|im_end|>\n'
        elif messages[0]['role'] == 'system':
            text = f'<|im_start|>system\n{system}<|im_end|>\n'
        for index, message in enumerate(messages):
            role, content = message['role'], (message.get('content') or '').strip()
            if index == 0 and role == 'system':
                continue
            if role == 'tool':
                if messages[index - 1]['role'] != 'tool':
                    text += '<|im_start|>user'
                text += f'\n<tool_response>\n{content}\n</tool_response>'
                if index + 1 == len(messages) or messages[index + 1]['role'] != 'tool':
                    text += '<|im_end|>\n'
                continue
            text += f'<|im_start|>{role}\n{content}'
            for number, call in enumerate(message.get('tool_calls') or []):
                text += ('\n\n' if content else '') if number == 0 else '\n'
                text += f"<tool_call>\n<function={call['function']['name']}>\n"
                for key, value in (call['function'].get('arguments') or {}).items():
                    text += f"<parameter={key}>\n{value if isinstance(value, str) else plain(value)}\n</parameter>\n"
                text += '</function>\n</tool_call>'
            text += '<|im_end|>\n'
        return text + '<|im_start|>assistant\n<think>\n\n</think>\n\n'

    def text(self, payload):
        check(payload)
        text = self.write(payload) if self.trusted else None
        if text is None:
            text = rendered(payload)
            self.learn(payload, text)
        return text


def grammar(schema):
    """GBNF for the small JSON shapes her web search asks for. Keys go in the order given."""
    quoted = lambda value: json.dumps(json.dumps(value, ensure_ascii=False), ensure_ascii=False)

    def rule(part):
        kind = part.get('type')
        if 'enum' in part:
            return '(' + ' | '.join(quoted(value) for value in part['enum']) + ')'
        if kind == 'object' and part.get('properties'):
            fields = [quoted(key) + ' ws ":" ws ' + rule(value) for key, value in part['properties'].items()]
            return '("{" ws ' + ' ws "," ws '.join(fields) + ' ws "}")'
        if kind == 'array':
            item = rule(part['items'])
            most = part.get('maxItems')
            more = '*' if not most else '{0,%d}' % (int(most) - 1)
            return f'("[" ws ({item} (ws "," ws {item}){more})? ws "]")'
        if kind == 'string':
            return '("\\"" char%s "\\"")' % ('{0,%d}' % int(part['maxLength']) if part.get('maxLength') else '*')
        if kind in ('boolean', 'integer'):
            return kind
        raise Decline('formato no admitido')
    if not isinstance(schema, dict):
        raise Decline('formato no admitido')
    return ('root ::= ' + rule(schema) + '\nws ::= [ \\n]?\nboolean ::= "true" | "false"\ninteger ::= "-"? [0-9]{1,9}\n'
            'char ::= [^"\\\\\\x00-\\x1F] | "\\\\" ["\\\\/bfnrt]\n')


def check(payload):
    if payload.get('model') != OLLAMA_MODEL or payload.get('think'):
        raise Decline('petición especial')
    if any(message.get('images') for message in payload['messages']):
        raise Decline('imagen')


def free_gpu():
    post('/api/generate', {'model': OLLAMA_MODEL, 'keep_alive': 0})
    for _ in range(40):
        with urllib.request.urlopen(OLLAMA + '/api/ps', timeout=5) as response:
            if not json.load(response).get('models'):
                break
        time.sleep(.1)
    time.sleep(.3)      # the driver reports the memory a moment later


def give_back():
    """Leave Karen's usual model ready for WhatsApp."""
    try:
        post('/api/generate', {'model': OLLAMA_MODEL, 'keep_alive': '10m', 'options': {'num_ctx': 16384}})
    except OSError:
        pass    # Ollama loads it by itself with the next message.


def parse_reply(text, tools):
    """Split the model's text into what it says and the tools it asks for."""
    schemas = {tool['function']['name']: tool['function'].get('parameters') or {} for tool in tools or []}
    calls = []
    for name, body in CALL.findall(text):
        if name not in schemas:
            raise Decline('herramienta desconocida')
        kinds, arguments = schemas[name].get('properties') or {}, {}
        for key, value in PARAMETER.findall(body):
            if (kinds.get(key) or {}).get('type') != 'string':
                try:
                    value = json.loads(value)
                except ValueError:
                    pass
            arguments[key] = value
        calls.append({'id': 'call_' + uuid.uuid4().hex[:8], 'function': {'name': name, 'arguments': arguments}})
    rest = CALL.sub('', text)
    if '<tool_call>' in rest or '<function=' in rest:
        raise Decline('petición de herramienta incompleta')
    return rest.strip(), calls


class ServerTurn:
    def __init__(self, engine, spawn=subprocess.Popen):
        self.engine, self.spawn, self.process = engine, spawn, None
        self.writing = threading.Lock()

    def stop(self):
        process = self.process
        if process:
            try:
                process.stdin.close()       # the helper aborts the turn when its input ends
            except OSError:
                pass

    def _write(self, value):
        try:
            with self.writing:
                self.process.stdin.write(json.dumps(value).encode() + b'\n')
                self.process.stdin.flush()
        except (OSError, ValueError, AttributeError) as error:
            raise RuntimeError('Se cortó la conexión con el servidor') from error

    def _beat(self, process):
        # If this computer goes off mid-turn, the server stops waiting for it.
        while not time.sleep(4) and self.process is process:
            try:
                self._write({'ping': 1})
            except RuntimeError:
                return

    def _infer(self, payload, renderer):
        """Yield display events; return the Ollama-shaped reply."""
        yield {'t': 'phase', 'phase': 'loading' if self.engine.name != MODEL else 'reading'}
        prompt, shape = renderer.text(payload), payload.get('format')
        rules, options = grammar(shape) if shape else None, payload.get('options') or {}
        # Small checks of her own, such as deciding what to search: not part of the answer.
        internal = bool(shape) or options.get('num_predict', 4096) <= 160
        if self.engine.name != MODEL:
            free_gpu()
        text, end = '', None
        for event in self.engine.complete(MODEL, prompt, options, rules):
            if event['t'] == 'token':
                text += event['text']
                event['phase'] = 'checking' if internal else 'calling' if '<tool_call>' in text else 'writing'
            event['silent'] = event.get('phase') in ('checking', 'calling') or internal     # lights up, but she does not say it
            if event['t'] == 'done':
                end = event
            else:
                yield event
        if end is None or end['reason'] == 'stopped':
            raise Decline('detenido')
        said, calls = parse_reply(text, payload.get('tools'))
        if not said and not calls:
            raise Decline('respuesta vacía')
        return {'model': OLLAMA_MODEL, 'message': {'role': 'assistant', 'content': said, **({'tool_calls': calls} if calls else {})},
                'done': True, 'done_reason': end['reason'], 'prompt_eval_count': end['prompt'], 'eval_count': end['tokens'],
                'eval_duration': int(end['seconds'] * 1e9)}

    def chat(self, text, session=SESSION):
        engine = self.engine
        engine.cancel.clear()
        if engine.name:
            engine.unload()     # a copy left by the local chat may be on the processor: take the GPU handover
        yield {'t': 'phase', 'phase': 'server'}
        lines, took_gpu, seen, missed, renderer = queue.Queue(), False, 0, '', Renderer()
        try:
            self.process = self.spawn(SSH, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except OSError as error:
            raise RuntimeError('No pude abrir la conexión con el servidor') from error

        def read(stream):
            for line in stream:
                lines.put(line)
            lines.put(None)
        threading.Thread(target=read, args=(self.process.stdout,), daemon=True).start()
        try:
            self._write({'text': text, 'session': session})
            threading.Thread(target=self._beat, args=(self.process,), daemon=True).start()
            deadline = time.monotonic() + TURN_SECONDS
            while True:
                if engine.cancel.is_set():
                    yield {'t': 'done', 'reason': 'stopped'}
                    return
                if time.monotonic() > deadline:
                    raise RuntimeError(ERRORS['tiempo'])
                try:
                    line = lines.get(timeout=.2)
                except queue.Empty:
                    continue
                if line is None:
                    raise RuntimeError('No pude conectar con el servidor de Karen')
                event = json.loads(line)
                if event['t'] == 'infer':
                    reply = None
                    try:
                        took_gpu = True
                        reply = yield from self._infer(event['payload'], renderer)
                        seen += 1
                    except Decline as error:
                        missed = str(error)
                    except (RuntimeError, OSError, ValueError, KeyError, TypeError) as error:
                        missed = 'fallo del motor'
                        print('turno devuelto a Ollama:', repr(error), flush=True)
                    if engine.cancel.is_set():
                        continue
                    if reply is None and engine.name:
                        engine.unload()         # Ollama needs the room to answer
                    self._write({'id': event['id'], 'reply': reply})
                    yield {'t': 'phase', 'phase': 'server' if reply and not reply['message'].get('tool_calls') else 'tools' if reply else 'server'}
                elif event['t'] == 'final':
                    yield {'t': 'final', 'text': event['text'], 'observed': seen, 'missed': missed}
                    yield {'t': 'done', 'reason': 'stop'}
                    return
                elif event['t'] == 'error':
                    raise RuntimeError(ERRORS.get(event['error'], 'Karen no pudo contestar: ' + str(event['error'])[:120]))
        finally:
            self.stop()
            process, self.process = self.process, None
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            if took_gpu:
                engine.unload()
                threading.Thread(target=give_back, daemon=True).start()
