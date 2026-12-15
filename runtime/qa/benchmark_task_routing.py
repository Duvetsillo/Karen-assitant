"""Synthetic routing replay through the real proxy and an existing loopback Ollama."""

import argparse
from contextlib import contextmanager
from datetime import datetime
import json
import os
from pathlib import Path
from queue import Queue
import re
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server_inference_proxy as proxy
from mindspace import resident_inference
from server_daily import TZ, normalize
from server_inference import Decision
from server_knowledge import VaultIndex
from server_mail_alerts import select_messages


OLLAMA = 'http://127.0.0.1:11434'
MODELS = {'qwen3.5:2b', 'qwen3.5:4b', 'qwen3.5:9b'}
TOKEN = 'benchmark-proxy-' * 3
RESIDENT_TOKEN = 'benchmark-resident-' * 3
NOW = datetime(2026, 12, 15, 8, tzinfo=TZ)
GREETING = 'Hola'
AGENDA = '¿Qué hay hoy en mi calendario?'
NOTE = 'Consulta Obsidian y redacta una frase sobre la decisión de Proyecto Mirlo. Cita el archivo.'
RESIDENT = 'Aqua, identifica tu nombre y explica en una frase si puedes consultar el calendario.'
REASON = ('Optimiza una mochila de capacidad 9. Cada objeto se puede usar una vez. '
          'A pesa 6 y vale 11. B pesa 5 y vale 10. C pesa 4 y vale 9. D pesa 3 y vale 5. '
          'Primero indica el par óptimo, su peso y valor total. Luego compara con A+D.')
SYSTEM = ('Eres Karen. Responde en español, de forma breve. Usa solo los datos suministrados. '
          'Si faltan datos, dilo. No afirmes haber ejecutado acciones externas.')


class LocalOllama:
    def __init__(self, gpu):
        self.http = build_opener(ProxyHandler({}))
        self.installed = {model['name'] for model in self.read('/api/tags')['models']} & MODELS
        self.gpu = gpu
        self.calls = []

    def read(self, path):
        with self.http.open(OLLAMA + path, timeout=3) as response:
            return json.load(response)

    def instrument(self, actual_open):
        def open_request(request, timeout):
            if request == OLLAMA + '/api/tags':
                return actual_open(request, timeout=3)
            if request.full_url != OLLAMA + '/api/chat':
                raise ValueError('Only loopback Ollama chat is allowed')
            payload = json.loads(request.data)
            if payload['model'] not in self.installed:
                raise ValueError('Model absent from the installed allowlist')
            payload.update(keep_alive=0)
            payload['options']['temperature'] = 0
            if self.gpu:
                payload['options'].pop('num_gpu', None)
            request.data = json.dumps(payload).encode()
            self.calls.append({
                'model': payload['model'], 'window_tokens': payload['options']['num_ctx'],
                'prompt_chars': sum(len(message['content']) for message in payload['messages']),
            })
            return actual_open(request, timeout=min(90, timeout))
        return open_request


def agenda(sources, failures=()):
    snapshot = normalize(sources, failures, NOW, 'morning')
    if ('calendario' in snapshot['failures'] or 'calendario' in snapshot['partial']
            or snapshot['invalid_events']):
        return 'No puedo verificar la agenda completa.'
    return '\n'.join(f"{event['start'][11:16]} {event['title']}" for event in snapshot['events']
                     ) or 'No hay eventos para hoy.'


def mail_alerts(messages, seen):
    if messages is None:
        return 'No pude consultar el correo.'
    selected = select_messages(messages, NOW.timestamp() - 60, seen)
    return [item['id'] for item in selected]


def propose(payload, *args, **kwargs):
    text = payload['messages'][-1]['content']
    if text == GREETING:
        return Decision(1, 'qwen3.5:2b', 'benchmark_chat', context=4096, output=64)
    if text == NOTE:
        return Decision(2, 'qwen3.5:4b', 'benchmark_draft', context=8192, output=192)
    if text == REASON and payload['model'] == 'qwen3.5:4b':
        return Decision(2, 'qwen3.5:4b', 'benchmark_reason', context=8192, output=512)
    return proxy_baseline(payload, *args, **kwargs)


proxy_baseline = proxy.route


@contextmanager
def isolated_proxy(root, ollama, index):
    identities = {}
    for agent in ('karen', 'aqua', 'rebecca'):
        identity = root / (agent + '.md')
        identity.write_text(f'Te llamas {agent.title()}. Solo puedes conversar por texto.',
                            encoding='utf-8')
        identities[agent] = [str(identity)]
    manifest = root / 'residents.json'
    manifest.write_text(json.dumps({'schema': 1, 'agents': identities}), encoding='utf-8')
    traces = Queue()
    original_read = Path.read_text

    def read(path, *args, **kwargs):
        if path == Path('/proc/meminfo') and not path.exists():
            return 'MemAvailable: 12000000 kB\n'
        return original_read(path, *args, **kwargs)

    def record(value, **kwargs):
        traces.put(json.loads(value))

    env = {'MINDSPACE_RESIDENT_TOKEN': RESIDENT_TOKEN, 'MINDSPACE_RESIDENTS_CONFIG': str(manifest)}
    with (patch.dict(os.environ, env, clear=True), patch.object(Path, 'read_text', read),
          patch.object(proxy, 'print', record, create=True),
          patch.object(resident_inference, 'print', record, create=True),
          proxy.Proxy(('127.0.0.1', 0), TOKEN) as server):
        server.vault = index
        server.opener.open = ollama.instrument(server.opener.open)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server, f'http://127.0.0.1:{server.server_port}', traces
        finally:
            server.shutdown()
            thread.join()


def chat(endpoint, traces, ollama, text, *, model='qwen3.5:4b', evidence=None, resident=False):
    messages = [{'role': 'system', 'content': SYSTEM}]
    if evidence is not None:
        messages.append({'role': 'system', 'content': 'Datos sintéticos de agenda: ' + evidence})
    messages.append({'role': 'user', 'content': text})
    path, token = '/api/chat', TOKEN
    payload = {'model': model, 'messages': messages, 'stream': False, 'think': False}
    if resident:
        path, token = '/mindspace/chat', RESIDENT_TOKEN
        payload = {'agent': 'aqua', 'history': [], 'text': text}
    wire = Request(endpoint + path, data=json.dumps(payload).encode(),
                   headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    calls_before = len(ollama.calls)
    started = perf_counter()
    error = None
    try:
        with ollama.http.open(wire, timeout=125) as response:
            frames = [json.loads(line) for line in response]
    except HTTPError as exc:
        with exc:
            error = json.load(exc)['error']
        frames = []
    total_ms = (perf_counter() - started) * 1000
    trace = traces.get(timeout=5)
    final = frames[-1] if frames else {}
    selected = trace['model']
    reply = ''.join(frame.get('message', {}).get('content', '') for frame in frames)
    calls = ollama.calls[calls_before:]
    if error is None and not final.get('done'):
        error = 'respuesta_incompleta'
    return {
        'selected': selected, 'calls': len(calls), 'context': calls,
        'selected_window': trace.get('num_ctx') if selected else None,
        'prompt_tokens': final.get('prompt_eval_count') if calls else None,
        'sources': trace.get('retrieved_sources'),
        'queue_ms': trace.get('queue_ms'), 'total_ms': round(total_ms, 3),
        **{label: round(final[key] / 1e6, 3) if calls and key in final else None
           for label, key in [('load_ms', 'load_duration'), ('prompt_ms', 'prompt_eval_duration'),
                              ('generation_ms', 'eval_duration')]},
        'reply': reply, 'error': error,
    }


def deterministic(operation):
    started = perf_counter()
    reply = operation()
    return {'selected': None, 'calls': 0, 'context': [],
            'total_ms': round((perf_counter() - started) * 1000, 3), 'reply': reply}


def reasoning_ok(reply):
    text = reply.replace('**', '')
    best = re.search(r'\b(?:B\s*(?:\+|y|,)\s*C|C\s*(?:\+|y|,)\s*B)\b', text)
    alternative = re.search(r'\bA\s*(?:\+|y|,)\s*D\b', text)
    if not best or not alternative or best.start() > alternative.start():
        return False
    best_claim = text[best.end():alternative.start()]
    return bool(re.search(r'\b9\b', best_claim) and re.search(r'\b19\b', best_claim)
                and re.search(r'\b16\b', text[alternative.end():]))


def exercise(server, endpoint, traces, ollama, variant):
    def ask(text, **kwargs):
        return chat(endpoint, traces, ollama, text, **kwargs)

    proposed = variant == 'propuesto'
    calendar = {'calendario': {'events': [
        {'id': '1', 'title': 'Ensayo Mirlo', 'start': '2026-12-15T10:30:00-04:00'}]}}
    expected = '10:30 Ensayo Mirlo'
    message = {'id': 'mail-1', 'subject': 'Prueba Mirlo', 'labels': ['UNREAD', 'IMPORTANT'],
               'received_at_ms': int(NOW.timestamp() * 1000)}

    def mail_check():
        new = mail_alerts([message], set())
        return [new, mail_alerts([message], set(new))]

    def emit(case, row, check, *, auxiliary=False):
        error = row.get('error')
        if error and not row['calls'] and row['selected'] not in ollama.installed:
            verdict = 'no_probado'
        else:
            verdict = 'correcto' if not error and check(row['reply']) else 'falló'
        print(json.dumps({'variant': variant, 'case': case, 'auxiliary': auxiliary,
                          'verdict': verdict, **row}, ensure_ascii=True), flush=True)

    with (patch.object(proxy, 'route', propose if proposed else proxy_baseline),
          patch.dict(os.environ, {'KAREN_ONLY_4B': str(int(variant == 'referencia_4b'))})):
        emit('saludo', ask(GREETING), lambda reply: bool(re.search(r'\bhola\b', reply, re.I)))
        if proposed:
            emit('agenda', deterministic(lambda: agenda(calendar)), lambda reply: reply == expected)
        else:
            emit('agenda', ask(AGENDA, evidence=agenda(calendar)),
                 lambda reply: '10:30' in reply and 'ensayo mirlo' in reply.lower())
        emit('correo', deterministic(mail_check), lambda reply: reply == [['mail-1'], []])
        emit('nota', ask(NOTE), lambda reply: (
            '17 de abril' in reply.lower() and 'Mirlo.md' in reply and 'entrega' in reply.lower()))
        emit('residente', ask(RESIDENT, resident=True),
             lambda reply: 'aqua' in reply.lower() and bool(re.search(r'\bno\b', reply, re.I)))
        reason = ask(REASON)
        emit('razonamiento', reason, reasoning_ok)
        if proposed and not reason.get('error') and not reasoning_ok(reason['reply']):
            emit('razonamiento_9b', ask(REASON, model='qwen3.5:9b'), reasoning_ok, auxiliary=True)
        emit('agenda_sin_datos', deterministic(lambda: agenda({'calendario': {'events': []}})),
             lambda reply: reply == 'No hay eventos para hoy.', auxiliary=True)
        emit('agenda_fuente_caída', deterministic(lambda: agenda({}, ['calendario'])),
             lambda reply: 'No puedo verificar' in reply, auxiliary=True)
        if proposed:
            emit('correo_fuente_caída', deterministic(lambda: mail_alerts(None, set())),
                 lambda reply: reply == 'No pude consultar el correo.', auxiliary=True)
        emit('nota_sin_datos', ask('Consulta Obsidian: proyecto Zumbelurio.'),
             lambda reply: 'No encontré evidencia' in reply, auxiliary=True)
        with patch.object(server, 'vault', None):
            emit('nota_fuente_caída', ask(NOTE), lambda reply: 'no está disponible' in reply,
                 auxiliary=True)
        emit('comando_exacto', ask('Responde solo OK'), lambda reply: reply == 'OK', auxiliary=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats', type=int, default=3, choices=range(1, 11))
    parser.add_argument('--gpu', action='store_true', help='Allow Ollama to offload to local GPU')
    args = parser.parse_args()
    ollama = LocalOllama(args.gpu)
    print(json.dumps({'installed': sorted(ollama.installed), 'gpu_allowed': args.gpu,
                      'repeats': args.repeats, 'ollama': ollama.read('/api/version')['version']}),
          flush=True)
    with TemporaryDirectory(prefix='karen-routing-') as directory:
        root = Path(directory)
        vault = root / 'vault'
        vault.mkdir()
        (vault / 'Mirlo.md').write_text('# Proyecto Mirlo\nDecisión: entregar el 17 de abril.',
                                      encoding='utf-8')
        index = VaultIndex(vault, root / 'index.sqlite')
        index.refresh()
        variants = ['base', 'propuesto', 'referencia_4b']
        for iteration in range(args.repeats):
            print(json.dumps({'iteration': iteration + 1}), flush=True)
            for variant in variants:
                with isolated_proxy(root, ollama, index) as (server, endpoint, traces):
                    exercise(server, endpoint, traces, ollama, variant)
            variants.append(variants.pop(0))


if __name__ == '__main__':
    main()
