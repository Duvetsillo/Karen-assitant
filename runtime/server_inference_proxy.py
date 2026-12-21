"""Authenticated loopback Ollama facade. No outbound tools or channel delivery."""
import hmac
import http.client
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import random
import socket
import sqlite3
import select
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import unquote
from server_knowledge import VaultIndex, evidence_message, needs_vault

from server_inference import (Admission, Decision, ModelManager, ReplyCache, Trace, route,
                              light_payload, valid_light_reply, LIGHT_PROFILES, intent_text)
from server_neural_events import NeuralEvents


class ClientAwareHTTPHandler(urllib.request.HTTPHandler):
    """Cancel native inference when its gateway HTTP client disconnects.

    Start monitoring before response headers: CPU prefill can take minutes.
    A duplicate socket permits shutdown even after urllib transfers ownership
    of the response file. No gateway process or model process is terminated.
    """

    def http_open(self, request):
        client = getattr(request, 'client_socket', None)
        done = getattr(request, 'client_done', None)
        cancelled = getattr(request, 'client_cancelled', None)
        if client is None or done is None:
            return super().http_open(request)

        class Connection(http.client.HTTPConnection):
            def connect(connection):
                super().connect()
                upstream = connection.sock.dup()

                def monitor():
                    try:
                        while not done.wait(.1):
                            ready, _, _ = select.select([client], [], [], 0)
                            if ready and not client.recv(1, socket.MSG_PEEK):
                                if cancelled is not None:
                                    cancelled.set()
                                upstream.shutdown(socket.SHUT_RDWR)
                                return
                    except (OSError, ValueError):
                        if not done.is_set():
                            if cancelled is not None:
                                cancelled.set()
                            try:
                                upstream.shutdown(socket.SHUT_RDWR)
                            except OSError:
                                pass
                    finally:
                        upstream.close()

                threading.Thread(target=monitor, daemon=True).start()

        return self.do_open(Connection, request)


def available_memory(backend_cgroup='/sys/fs/cgroup/system.slice/ollama.service', cgroup_root='/sys/fs/cgroup'):
    try:
        data = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
        available = int(data['MemAvailable'].split()[0]) * 1024
        # Measure the backend and its ancestors, not this proxy's 512 MB limit.
        # The proxy budget does not describe RAM available for model residency.
        current = Path(backend_cgroup)
        root = Path(cgroup_root)
        if not current.is_dir() or not current.is_relative_to(root):
            return None
        while current.is_relative_to(root):
            limit = (current / 'memory.max').read_text().strip()
            if limit != 'max':
                stats = dict(line.split() for line in (current / 'memory.stat').read_text().splitlines())
                used = int((current / 'memory.current').read_text())
                # Inactive file cache is reclaimable, unlike anonymous/KV memory.
                used = max(0, used - int(stats.get('inactive_file', 0)))
                available = min(available, int(limit) - used)
            if current == root:
                break
            current = current.parent
        return max(0, available)
    except (OSError, ValueError, StopIteration):
        return None


class Proxy(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, token, fast_enabled=False, workspace=None, residency_limit=1, profiles=None, evaluation=False):
        if len(token) < 32:
            raise ValueError('Proxy token must contain at least 32 characters')
        self.token = token
        self.catalog = set()
        self.catalog_until = 0
        self.fast_enabled = fast_enabled
        if fast_enabled and (residency_limit < 2 or workspace is None):
            raise ValueError('Fast greetings require reviewed workspace and dual residency')
        self.workspace = workspace
        self.evaluation = evaluation
        self.profiles = frozenset(profiles or {'greeting'})
        if not self.profiles <= LIGHT_PROFILES:
            raise ValueError('Unreviewed task profile')
        self.admission = Admission()
        self.manager = ModelManager()
        self.reply_cache = ReplyCache()
        self.cache_enabled = os.environ.get('KAREN_REPLY_CACHE', '1') == '1'
        self.instant_greetings = os.environ.get('KAREN_INSTANT_GREETINGS', '1') == '1'
        self.threads = int(os.environ.get('KAREN_INFERENCE_THREADS', '4'))
        if self.threads not in {4, 6, 8}:
            raise ValueError('Unreviewed CPU thread count')
        self.windows_compute = None
        if os.environ.get('KAREN_WINDOWS_COMPUTE') == '1':
            from windows_compute import WindowsCompute

            try:
                self.windows_compute = WindowsCompute.configured()
            except (OSError, ValueError, KeyError):
                print(json.dumps({'kind': 'optional_gpu', 'backend': 'cpu', 'reason': 'worker_credential_unavailable'}),
                      flush=True)
        self.neural = NeuralEvents()
        self.vault = None
        self.vault_stop = threading.Event()
        vault_path = os.environ.get('KAREN_VAULT_PATH')
        if vault_path:
            self.vault = VaultIndex(vault_path, os.environ['KAREN_VAULT_INDEX'])
            self.vault.start(self.vault_stop)
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), ClientAwareHTTPHandler())
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, *args):
        pass  # Default logging includes untrusted URL paths.

    def authorized(self):
        return hmac.compare_digest(self.headers.get('Authorization', '').encode(),
                                   ('Bearer ' + self.server.token).encode())

    def respond(self, status, body):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        if getattr(self, 'request_id', None):
            self.send_header('X-Karen-Request-Id', self.request_id)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.authorized():
            self.respond(401, {'error': 'unauthorized'})
            return
        if self.path == '/health':
            self.respond(200, {'ready': True, 'queue_depth': len(self.server.admission.waiters),
                               'busy': self.server.admission.busy})
        elif self.path.startswith('/neural/snapshot?after='):
            try:
                after = int(self.path.split('=', 1)[1])
                if not 0 <= after <= 2**63 - 1:
                    raise ValueError('Invalid cursor')
                self.respond(200, self.server.neural.snapshot(after))
            except ValueError:
                self.respond(400, {'error': 'invalid_cursor'})
        elif self.path in {'/api/tags', '/api/ps', '/api/version'}:
            self.read_upstream()
        else:
            self.respond(404, {'error': 'unsupported'})

    def read_upstream(self, data=None):
        try:
            request = urllib.request.Request('http://127.0.0.1:11434' + self.path,
                data=data, headers={'Content-Type': 'application/json'})
            with self.server.opener.open(request, timeout=5) as response:
                body = response.read(1024 * 1024 + 1)
                if len(body) > 1024 * 1024:
                    raise ValueError('Response too large')
                self.respond(200, json.loads(body))
        except (OSError, ValueError):
            self.respond(503, {'error': 'ollama_unavailable'})

    def do_POST(self):
        if self.path == '/hindsight/api/chat':
            from hindsight_memory.inference import handle_memory
            handle_memory(self)
            return
        if self.path == '/mindspace/chat':
            from mindspace.resident_inference import handle_resident
            handle_resident(self)
            return
        if not self.authorized():
            self.respond(401, {'error': 'unauthorized'})
            return
        if self.path not in {'/api/chat', '/api/show'}:
            self.respond(404, {'error': 'unsupported'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 1024 * 1024 or self.headers.get('Transfer-Encoding'):
                raise ValueError('Invalid body size')
            data = self.rfile.read(length)
            def invalid_constant(value):
                raise ValueError('Non-finite number')
            payload = json.loads(data, parse_constant=invalid_constant)
            if not isinstance(payload, dict):
                raise ValueError('Invalid body')
            json.dumps(payload, allow_nan=False)
            if not isinstance(payload.get('model'), str) or payload['model'] not in {'qwen3.5:9b', 'qwen3.5:4b'}:
                raise ValueError('Unregistered model')
            if self.path == '/api/show':
                self.read_upstream(data)
                return
            messages = payload.get('messages')
            if not isinstance(messages, list) or not all(isinstance(m, dict) for m in messages):
                raise ValueError('Invalid messages')
            if not isinstance(payload.get('options', {}), dict):
                raise ValueError('Invalid options')
            predict = payload.get('options', {}).get('num_predict', 2048)
            if type(predict) is not int or not 1 <= predict <= 32768:
                raise ValueError('Invalid token budget')
            priority = self.headers.get('X-Karen-Priority', '0')
            if priority not in {'0', '1', '2', '3', '4'}:
                raise ValueError('Invalid priority')
            if type(payload.get('stream', True)) is not bool:
                raise ValueError('Invalid streaming flag')
            if not all(isinstance(m.get('role'), str) and
                       m['role'] in {'system', 'user', 'assistant', 'tool'} for m in messages):
                raise ValueError('Invalid role')
        except (ValueError, OSError, RecursionError):
            self.respond(400, {'error': 'invalid_request'})
            return
        self.chat(payload)

    def chat(self, payload):
        trace = Trace()
        self.request_id = trace.request_id
        trace.tool_results = sum(m.get('role') == 'tool' for m in payload['messages'])
        last = payload['messages'][-1]
        trace.context_sizes = {'last_user_chars': len(last.get('content', '')),
                              'history_messages': len(payload['messages']),
                              'previous_tool_calls': int(bool(len(payload['messages']) > 1 and
                                  payload['messages'][-2].get('tool_calls')))}
        decision = Decision(3, 'qwen3.5:9b', 'quality_preserving_default')
        final, ttft, error, headers_sent = None, None, None, False
        client_done = threading.Event()
        client_cancelled = threading.Event()
        compact, cache_key = None, None
        self.server.neural.emit(trace.request_id, 'routing')
        try:
            with trace.stage('routing'):
                memory = available_memory() if self.server.fast_enabled else None
                fast = self.server.fast_enabled and memory is not None and memory >= 8 * 1024**3
                profiles = self.server.profiles
                requested = self.headers.get('X-Karen-Evaluate-Profile')
                if requested:
                    if not self.server.evaluation or requested not in LIGHT_PROFILES:
                        self.respond(403, {'error': 'evaluation_disabled'})
                        return
                    profiles = {requested}
                decision = route(payload, {'qwen3.5:9b', 'qwen3.5:4b', 'qwen3.5:2b'}, fast,
                                 enabled_profiles=profiles,
                                 instant_greetings=self.server.instant_greetings)
                if decision.reason in {'quality_preserving_default', 'requires_tools', 'tool_continuation'}:
                    decision = replace(decision, timeout=min(decision.timeout, 180))
            if decision.reply is not None:
                reply = decision.reply
                if decision.reason == 'exact_greeting':
                    lead = reply.split('.',1)[0]
                    reply = random.choice((reply, lead+'. Te escucho.', lead+'. Lista para ayudarte.'))
                final = {'model': payload['model'], 'message': {'role': 'assistant', 'content': reply},
                         'done': True, 'done_reason': 'stop', 'eval_count': 0, 'prompt_eval_count': 0,
                         'total_duration': 0, 'load_duration': 0, 'eval_duration': 0,
                         'prompt_eval_duration': 0}
                with trace.stage('send'):
                    self.respond(200, final)
                return
            rows = None
            if last.get('role') == 'user' and isinstance(last.get('content'), str) and needs_vault(intent_text(last['content'])):
                with trace.stage('memory'):
                    ready = (self.server.vault is not None and self.server.vault.last_refresh is not None
                             and not self.server.vault.last_error)
                    rows = self.server.vault.search(intent_text(last['content'])) if ready else []
                    trace.retrieved_sources = len(rows)
                    self.server.neural.emit(trace.request_id, 'memory', decision.model)
                # A source outage is explicit; never let a model invent personal records.
                if not ready or not rows:
                    reply = ('La fuente Obsidian no está disponible ahora.' if not ready else
                             'No encontré evidencia suficiente en las notas indexadas de Obsidian.')
                    final = {'model': payload['model'], 'message': {'role':'assistant','content':reply},
                             'done':True, 'done_reason':'stop', 'eval_count':0, 'prompt_eval_count':0}
                    self.respond(200, final)
                    return
                payload = {**payload, 'messages': [*payload['messages'][:-1],
                    {**last, 'content': last['content'] + '\n\n' + evidence_message(rows)}]}
                payload = {k:v for k,v in payload.items() if k not in {'tools','tool_choice'}}
            if decision.reason.startswith('evaluated_'):
                try:
                    with trace.stage('prompt'):
                        # Classification uses the original turn; source excerpts do not
                        # change the selected task or bypass its input budget.
                        original = {**payload, 'messages': [*payload['messages'][:-1], last]}
                        compact = light_payload(original, self.server.workspace,
                                                decision.reason.removeprefix('evaluated_'))
                        if rows is not None:
                            compact['messages'][-1] = dict(payload['messages'][-1])
                            compact['messages'][-1]['content'] = intent_text(
                                compact['messages'][-1]['content'],preserve=True)
                    if self.server.cache_enabled and decision.reason in {'evaluated_greeting', 'evaluated_social'}:
                        cache_key = self.server.reply_cache.key(payload, compact)
                        final = self.server.reply_cache.get(cache_key)
                        if final is not None:
                            trace.cache_hit = True
                            ttft = round((time.monotonic() - trace.started) * 1000, 3)
                            with trace.stage('send'):
                                self.respond(200, final)
                            return
                except (OSError, ValueError, TypeError):
                    decision = Decision(3, 'qwen3.5:9b', 'light_profile_fallback')
            self.server.neural.emit(trace.request_id, 'processing', decision.model)
            if any(m.get('role') == 'tool' for m in payload['messages'][-2:]):
                self.server.neural.emit(trace.request_id, 'tools', decision.model, 'tool_result')
            # No /tags call on deterministic requests: they survive an Ollama outage.
            if time.monotonic() >= self.server.catalog_until:
                with self.server.opener.open('http://127.0.0.1:11434/api/tags', timeout=3) as response:
                    raw = response.read(1024 * 1024 + 1)
                    if len(raw) > 1024 * 1024:
                        raise ValueError('Catalog too large')
                    self.server.catalog = {m['name'] for m in json.loads(raw).get('models', [])}
                    self.server.catalog_until = time.monotonic() + 30
            if decision.model not in self.server.catalog:
                if decision.tier < 3 and 'qwen3.5:9b' in self.server.catalog:
                    decision = Decision(3, 'qwen3.5:9b', 'optional_model_unavailable')
                else:
                    self.respond(503, {'error': 'model_unavailable'})
                    error = 'upstream'
                    return
            if not self.server.manager.permitted(decision.model):
                if decision.tier < 3 and self.server.manager.permitted('qwen3.5:9b'):
                    decision = Decision(3, 'qwen3.5:9b', 'optional_circuit_open')
                else:
                    self.respond(503, {'error': 'model_circuit_open'})
                    error = 'upstream'
                    return
            with trace.stage('queue'):
                lease = self.server.admission.lease(priority=int(self.headers.get('X-Karen-Priority', '0')), timeout=30)
                lease.__enter__()
            try:
                # Long OpenClaw histories may still end in an isolated public
                # turn. Only the canonical allowlisted prompt leaves CT101.
                if (decision.reason == 'quality_preserving_default' and fast and rows is None
                        and self.server.windows_compute is not None and not client_cancelled.is_set()):
                    from windows_compute import public_windows_turn
                    public = public_windows_turn(payload, self.server.workspace, profiles)
                    if public is not None:
                        profile, compact = public
                        compact['options'] = {'num_ctx': 4096, 'num_predict': 128}
                        windows_done = threading.Event()
                        try:
                            with trace.stage('upstream'):
                                candidate = self.server.windows_compute.evaluated(
                                    compact, profile, payload, valid_light_reply,
                                    (self.server.opener, self.connection, windows_done, client_cancelled))
                        finally:
                            windows_done.set()
                        if client_cancelled.is_set():
                            raise ConnectionResetError('Client cancelled inference')
                        if candidate is not None:
                            final = candidate
                            decision = replace(decision, model=final['model'], tier=2,
                                               reason='windows_public_' + profile, context=4096, output=128)
                            trace.calls += 1
                            trace.model_ttft_ms = final.get('worker_ttft_ms')
                            ttft = round((time.monotonic() - trace.started) * 1000, 3)
                            self.server.neural.emit(trace.request_id, 'generating', decision.model)
                            with trace.stage('send'):
                                self.respond(200, final)
                            return
                if decision.reason.startswith('evaluated_'):
                    # Buffer the small reply so invalid/tool-bearing output cannot
                    # reach the gateway. Only a verified error may escalate once.
                    candidate = None
                    try:
                        profile = decision.reason.removeprefix('evaluated_')
                        trace.context_sizes = {
                            'system_chars_before': sum(len(m['content']) for m in payload['messages'] if m['role'] == 'system'),
                            'system_chars_after': len(compact['messages'][0]['content']),
                            'tool_schemas_before': len(payload.get('tools', [])), 'tool_schemas_after': 0}
                        compact.update(model=decision.model, stream=True, think=decision.reasoning,
                                       keep_alive=self.server.manager.keep_alive(decision.model, available_memory()))
                        compact['options'] = {**payload.get('options', {}), 'num_ctx': decision.context,
                            'num_thread': self.server.threads, 'num_gpu': 0, 'num_predict': decision.output}
                        if rows is None and self.server.windows_compute is not None and not client_cancelled.is_set():
                            windows_done = threading.Event()
                            try:
                                with trace.stage('upstream'):
                                    candidate = self.server.windows_compute.evaluated(compact, profile, payload,
                                        valid_light_reply, (self.server.opener, self.connection, windows_done,
                                                            client_cancelled))
                            finally:
                                windows_done.set()
                            if client_cancelled.is_set():
                                raise ConnectionResetError('Client cancelled inference')
                            if candidate is not None:
                                trace.calls += 1
                                trace.prompt_chars = sum(len(m['content']) for m in compact['messages'])
                                final = candidate
                                decision = replace(decision, model=final['model'], tier=2,
                                    reason='windows_' + profile, context=min(4096, decision.context),
                                    output=min(160, decision.output))
                                trace.model_ttft_ms = final.get('worker_ttft_ms')
                                self.server.neural.emit(trace.request_id, 'generating', decision.model)
                                print(json.dumps({'kind': 'optional_gpu', 'request_id': trace.request_id,
                                                  'backend': 'windows'}), flush=True)
                                ttft = round((time.monotonic() - trace.started) * 1000, 3)
                                with trace.stage('send'):
                                    self.respond(200, final)
                                return
                        trace.calls += 1
                        trace.prompt_chars = sum(len(m.get('content', '')) for m in compact['messages'])
                        request = urllib.request.Request('http://127.0.0.1:11434/api/chat',
                            data=json.dumps(compact).encode(), headers={'Content-Type': 'application/json'})
                        request.client_socket, request.client_done = self.connection, client_done
                        request.client_cancelled = client_cancelled
                        with trace.stage('upstream'):
                            with self.server.opener.open(request, timeout=decision.timeout) as response:
                                content, size, candidate = [], 0, None
                                for raw in response:
                                    size += len(raw)
                                    if size > 1024 * 1024 or time.monotonic() - trace.started > decision.timeout:
                                        raise ValueError('Light reply exceeds budget')
                                    event = json.loads(raw)
                                    if event.get('error'):
                                        raise ValueError('Upstream light reply failed')
                                    message = event.get('message', {})
                                    if message.get('tool_calls'):
                                        raise ValueError('Unexpected light tool call')
                                    trace.thinking_chars += len(message.get('thinking', ''))
                                    if message.get('content'):
                                        content.append(message['content'])
                                        if trace.model_ttft_ms is None:
                                            trace.model_ttft_ms = round((time.monotonic() - trace.started) * 1000, 3)
                                    if event.get('done'):
                                        candidate = event
                                if candidate is None:
                                    raise ValueError('Incomplete light reply')
                                candidate['message'] = {**candidate.get('message', {}), 'content': ''.join(content)}
                        if not valid_light_reply(candidate, profile, payload):
                            raise ValueError('Invalid greeting')
                        if rows and not any(row['path'] in unquote(candidate['message']['content']) for row in rows):
                            # Cite retrieved evidence by code, without another model
                            # call merely to reproduce filenames and relative paths.
                            candidate['message']['content'] += '\n\nNotas recuperadas:\n' + '\n'.join(
                                '['+row['title']+']('+row['path']+')' for row in rows)
                        final = candidate
                        if cache_key is not None:
                            self.server.reply_cache.put(cache_key, final)
                        self.server.neural.emit(trace.request_id, 'generating', decision.model)
                        ttft = round((time.monotonic() - trace.started) * 1000, 3)
                        with trace.stage('send'):
                            self.respond(200, final)
                        self.server.manager.completed(decision.model, True)
                        return
                    except (BrokenPipeError, ConnectionResetError):
                        raise
                    except (OSError, ValueError, TypeError):
                        if client_cancelled.is_set():
                            raise ConnectionResetError('Client cancelled inference')
                        if trace.calls:
                            self.server.manager.completed(decision.model, False)
                        if rows:
                            # Never spend another large prefill just to repair a
                            # citation. Return bounded, attributed evidence instead.
                            excerpts = ['['+r['title']+']('+r['path']+')\n> '+
                                r['body'][:650].replace('\n','\n> ') for r in rows[:2]]
                            final = {**(candidate or {}), 'model':decision.model,
                                'message':{'role':'assistant','content':
                                    'No pude elaborar un resumen fiable. Encontré estas notas relevantes:\n\n'+
                                    '\n\n'.join(excerpts)},'done':True,'done_reason':'stop'}
                            self.respond(200,final)
                            return
                        decision = Decision(3, 'qwen3.5:9b', 'light_profile_fallback')
                        self.server.neural.emit(trace.request_id, 'routing', decision.model, 'fallback')
                # No history, personality or tool schema is silently truncated.
                # Context is a capacity bound, not an invented token estimate.
                payload = {**payload, 'model': decision.model,
                    'keep_alive': self.server.manager.keep_alive(decision.model, available_memory()),
                    'options': {**payload.get('options', {}), 'num_ctx': decision.context,
                                'num_thread': self.server.threads, 'num_gpu': 0,
                                'num_predict': min(decision.output,
                                    max(1, int(payload.get('options', {}).get('num_predict', decision.output))))}}
                if decision.tier < 3:
                    payload['think'] = False
                elif decision.reason in {'requires_tools', 'tool_continuation'}:
                    payload['options']['temperature'] = 0
                    payload['think'] = False
                trace.calls += 1
                trace.prompt_chars = sum(len(m.get('content', '')) for m in payload['messages'])
                request = urllib.request.Request('http://127.0.0.1:11434/api/chat',
                    data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
                request.client_socket, request.client_done = self.connection, client_done
                request.client_cancelled = client_cancelled
                stream = payload.get('stream', True)
                with trace.stage('upstream'):
                    with self.server.opener.open(request, timeout=decision.timeout) as response:
                        self.send_response(200)
                        self.send_header('Content-Type', 'application/x-ndjson' if stream else 'application/json')
                        self.send_header('X-Karen-Request-Id', trace.request_id)
                        self.end_headers()
                        headers_sent = True
                        if not stream:
                            raw = response.read(8 * 1024 * 1024 + 1)
                            if len(raw) > 8 * 1024 * 1024:
                                raise ValueError('Response too large')
                            final = json.loads(raw)
                            self.server.neural.emit(trace.request_id, 'generating', decision.model)
                            self.wfile.write(raw)
                        else:
                            size, has_output = 0, False
                            for raw in response:
                                size += len(raw)
                                if size > 8 * 1024 * 1024 or time.monotonic() - trace.started > decision.timeout:
                                    raise TimeoutError('Request deadline')
                                event = json.loads(raw)
                                message = event.get('message', {})
                                has_output = has_output or bool(message.get('content') or message.get('tool_calls'))
                                if event.get('done') and not has_output:
                                    raise ValueError('Empty upstream reply')
                                trace.thinking_chars += len(event.get('message', {}).get('thinking', ''))
                                if event.get('message', {}).get('content') or event.get('message', {}).get('thinking'):
                                    self.server.neural.emit(trace.request_id, 'generating', decision.model)
                                if event.get('error'):
                                    raise ValueError('Upstream error')
                                if ttft is None and event.get('message', {}).get('content'):
                                    ttft = round((time.monotonic() - trace.started) * 1000, 3)
                                    trace.model_ttft_ms = ttft
                                if event.get('done'):
                                    final = event
                                self.wfile.write(raw)
                                self.wfile.flush()
                            if not final:
                                raise ValueError('Incomplete stream')
                self.server.manager.completed(decision.model, True)
            finally:
                lease.__exit__(None, None, None)
        except (BrokenPipeError, ConnectionResetError):
            error = 'client'
        except (OSError, ValueError, TypeError, TimeoutError, sqlite3.Error) as exc:
            error = 'client' if client_cancelled.is_set() else (
                'timeout' if isinstance(exc, (TimeoutError, socket.timeout)) else 'upstream')
            # Admission pressure is not evidence that a healthy model failed.
            if trace.calls and error != 'client':
                self.server.manager.completed(decision.model, False)
            if not headers_sent and error != 'client':
                self.respond(503, {'error': error})
            elif headers_sent and stream and error != 'client':
                # A started NDJSON response cannot change its HTTP status.
                # Tell the gateway the stream failed instead of silently ending it.
                try:
                    self.wfile.write((json.dumps({'error': error}) + '\n').encode())
                    self.wfile.flush()
                except OSError:
                    pass
        finally:
            client_done.set()
            report = trace.report(decision, final, ttft, error)
            self.server.neural.finish(trace.request_id, report, decision.model)
            print(json.dumps(report), flush=True)


def main():
    server = Proxy(('127.0.0.1', 11435), os.environ.get('KAREN_INFERENCE_TOKEN', ''),
                   os.environ.get('KAREN_FAST_GREETINGS') == '1',
                   '/var/lib/karen/workspace', int(os.environ.get('KAREN_MODEL_RESIDENCY_LIMIT', '1')),
                   os.environ.get('KAREN_LIGHT_PROFILES', 'greeting').split(','),
                   os.environ.get('KAREN_EVALUATE_PROFILES') == '1')
    try:
        server.serve_forever(poll_interval=.25)
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
