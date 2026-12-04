"""Authenticated loopback Ollama facade. No outbound tools or channel delivery."""
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import time
import urllib.error
import urllib.request

from server_inference import Admission, Decision, ModelManager, Trace, route


def available_memory():
    try:
        data = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
        available = int(data['MemAvailable'].split()[0]) * 1024
        # systemd can put the service in a descendant cgroup: inspect ancestors.
        relative = next(line.split('::', 1)[1] for line in
                        Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
        current = Path('/sys/fs/cgroup') / relative.lstrip('/')
        while current.is_relative_to('/sys/fs/cgroup'):
            limit = (current / 'memory.max').read_text().strip()
            if limit != 'max':
                stats = dict(line.split() for line in (current / 'memory.stat').read_text().splitlines())
                used = int((current / 'memory.current').read_text())
                # Inactive file cache is reclaimable, unlike anonymous/KV memory.
                used = max(0, used - int(stats.get('inactive_file', 0)))
                available = min(available, int(limit) - used)
            if current == Path('/sys/fs/cgroup'):
                break
            current = current.parent
        return max(0, available)
    except (OSError, ValueError, StopIteration):
        return None


class Proxy(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, token, fast_enabled=False):
        if len(token) < 32:
            raise ValueError('Proxy token must contain at least 32 characters')
        self.token = token
        self.catalog = set()
        self.catalog_until = 0
        self.fast_enabled = fast_enabled
        self.admission = Admission()
        self.manager = ModelManager()
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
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
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.authorized():
            self.respond(401, {'error': 'unauthorized'})
            return
        if self.path == '/health':
            self.respond(200, {'ready': True, 'queue_depth': len(self.server.admission.waiters),
                               'busy': self.server.admission.busy})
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
        decision = Decision(3, 'qwen3.5:9b', 'quality_preserving_default')
        final, ttft, error, headers_sent = None, None, None, False
        try:
            with trace.stage('routing'):
                decision = route(payload, {'qwen3.5:9b', 'qwen3.5:4b'}, self.server.fast_enabled)
            if decision.reply is not None:
                final = {'model': payload['model'], 'message': {'role': 'assistant', 'content': decision.reply},
                         'done': True, 'done_reason': 'stop', 'eval_count': 0, 'prompt_eval_count': 0,
                         'total_duration': 0, 'load_duration': 0, 'eval_duration': 0,
                         'prompt_eval_duration': 0}
                with trace.stage('send'):
                    self.respond(200, final)
                return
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
                self.respond(503, {'error': 'model_circuit_open'})
                error = 'upstream'
                return
            with trace.stage('queue'):
                lease = self.server.admission.lease(priority=int(self.headers.get('X-Karen-Priority', '0')), timeout=30)
                lease.__enter__()
            try:
                # No history, personality or tool schema is silently truncated.
                # Context is a capacity bound, not an invented token estimate.
                payload = {**payload, 'model': decision.model,
                    'keep_alive': self.server.manager.keep_alive(decision.model, available_memory()),
                    'options': {**payload.get('options', {}), 'num_ctx': decision.context,
                                'num_thread': 4, 'num_gpu': 0,
                                'num_predict': min(decision.output,
                                    max(1, int(payload.get('options', {}).get('num_predict', decision.output))))}}
                if decision.tier < 3:
                    payload['think'] = False
                trace.calls += 1
                request = urllib.request.Request('http://127.0.0.1:11434/api/chat',
                    data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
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
                            self.wfile.write(raw)
                        else:
                            size = 0
                            for raw in response:
                                size += len(raw)
                                if size > 8 * 1024 * 1024 or time.monotonic() - trace.started > decision.timeout:
                                    raise TimeoutError('Request deadline')
                                event = json.loads(raw)
                                if event.get('error'):
                                    raise ValueError('Upstream error')
                                if ttft is None and event.get('message', {}).get('content'):
                                    ttft = round((time.monotonic() - trace.started) * 1000, 3)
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
        except (OSError, ValueError, TypeError, TimeoutError) as exc:
            error = 'timeout' if isinstance(exc, (TimeoutError, socket.timeout)) else 'upstream'
            self.server.manager.completed(decision.model, False)
            if not headers_sent:
                self.respond(503, {'error': error})
        finally:
            print(json.dumps(trace.report(decision, final, ttft, error)), flush=True)


def main():
    server = Proxy(('127.0.0.1', 11435), os.environ.get('KAREN_INFERENCE_TOKEN', ''),
                   os.environ.get('KAREN_FAST_GREETINGS') == '1')
    try:
        server.serve_forever(poll_interval=.25)
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
