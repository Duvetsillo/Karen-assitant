"""Independent deterministic authorization service. No shell, tools, plugins or LLM policy.

CLI stop writes the external latch even if this process or inference hangs. No
HTTP route can clear it. Run under a separate restricted OS identity in production.
"""
import argparse
import json
from pathlib import Path
import sqlite3
import threading
import time

from server_inference import Admission
from .bridge import ProxyTextBridge
from .http_support import LocalHandler, LocalServer
from .projects import validate_command
from .resident_inference import OutputLimitError
from .registry import FOUNDERS
from .storage import Audit, digest, identifier, validate_event


class Guardian:
    def __init__(self, audit_path, stop_path, adapters=None):
        self.audit = Audit(audit_path)
        self.stop_path = Path(stop_path)
        if not self.stop_path.parent.is_dir():
            raise ValueError('Missing administrative latch directory')
        self.adapters = dict(adapters or {})
        if not set(self.adapters) <= FOUNDERS:
            raise ValueError('Unregistered adapter')
        self.admission = Admission(limit=8)
        self.active = {}
        self.lock = threading.Lock()

    def blocked(self, agent=None):
        try:
            self.stop_path.parent.stat()
            # lstat also treats a broken symlink as a stop, rather than bypassing it.
            try:
                self.stop_path.lstat()
                return True
            except FileNotFoundError:
                pass
            if agent:
                try:
                    self.stop_path.with_name('SUSPEND-' + agent).lstat()
                    return True
                except FileNotFoundError:
                    pass
            return False
        except OSError:
            return True

    def stop(self):
        # Blocking first does not depend on audit availability.
        self.stop_path.touch(exist_ok=True)
        with self.lock:
            for cancel in self.active.values():
                cancel.set()
        self.audit.write('', '', 'emergency_stop', 'blocked')

    def cancel(self, request_id):
        identifier(request_id)
        with self.lock:
            cancel = self.active.get(request_id)
            if cancel:
                cancel.set()
        # Also reserve operations cancelled before dispatch registration. Durable
        # cancellation prevents a queued request from starting after a restart.
        try:
            self.audit.claim(request_id, '', 'cancelled_before_dispatch', 'cancelled')
        except sqlite3.IntegrityError:
            pass
        self.audit.write(request_id, '', 'cancel', 'cancelled')

    def status(self):
        with self.lock:
            active = list(self.active)
        return {'stopped': self.blocked(), 'autonomy': False, 'tools_enabled': False,
                'configured_adapters': sorted(self.adapters), 'active': active,
                'suspended': [a for a in sorted(FOUNDERS) if self.blocked(a)],
                'audit': self.audit.recent()}

    def authorize_event(self, event):
        validate_event(event, time.time())
        allowed = not self.blocked(event['actor']) and not self.blocked(event['recipient'])
        self.audit.write(event['id'], event['actor'], 'operator_relay', 'permitted' if allowed else 'denied',
                         digest(event))
        if not allowed:
            raise PermissionError('Internal conversations stopped')

    def authorize_project(self, command):
        validate_command(command)
        participants = {command['actor'], command['recipient']}
        if command['action'] == 'create':
            participants.update(task['agent'] for task in command['tasks'])
        allowed = command['action'] in {'cancel', 'release'} or not any(self.blocked(agent) for agent in participants)
        self.audit.write(command['id'], command['actor'], 'project.' + command['action'],
                         'permitted' if allowed else 'denied', digest(command))
        if not allowed:
            raise PermissionError('Project activity stopped')

    def stream(self, request):
        if set(request) != {'id', 'agent', 'text', 'history'}:
            self.audit.write('', '', 'unknown_operation', 'denied')
            raise PermissionError('Unrecognized fields')
        request_id, agent = identifier(request['id']), request['agent']
        text, history = request['text'], request['history']
        if agent not in FOUNDERS or not isinstance(text, str) or not 0 < len(text.strip()) <= 4000:
            raise ValueError('Invalid agent or text')
        if (not isinstance(history, list) or len(history) > 12 or
                any(not isinstance(m, dict) or set(m) != {'role', 'content'} or
                    m['role'] not in {'user', 'assistant'} or not isinstance(m['content'], str)
                    for m in history) or sum(len(m['content']) for m in history) > 10000):
            raise ValueError('Invalid history')
        fingerprint = digest(request)
        if self.blocked(agent) or agent not in self.adapters:
            self.audit.write(request_id, agent, 'chat.text', 'denied', fingerprint)
            raise PermissionError('Stopped, suspended or unavailable')
        cancel = threading.Event()
        with self.lock:
            if request_id in self.active:
                raise PermissionError('Duplicate operation')
            if len(self.active) >= 8:
                raise TimeoutError('Queue full')
            self.active[request_id] = cancel
        started, finished = time.monotonic(), threading.Event()

        def watch_latch():
            while not finished.wait(.05):
                if self.blocked(agent) or time.monotonic() - started >= 120:
                    cancel.set()
                    return

        watcher = threading.Thread(target=watch_latch, daemon=True)
        watcher.start()
        try:
            # Durable claim before inference. A crash never silently replays work.
            self.audit.claim(request_id, agent, fingerprint)
            with self.admission.lease(priority=0 if agent == 'karen' else 1, timeout=30, cancel=cancel):
                if cancel.is_set() or self.blocked(agent):
                    raise InterruptedError('Cancelled')
                completion = None
                for frame in self.adapters[agent].stream(history, text, cancel):
                    if cancel.is_set() or self.blocked(agent):
                        raise InterruptedError('Cancelled')
                    if frame.get('type') == 'done':
                        completion = frame
                    else:
                        yield frame
                if completion is None:
                    raise ConnectionError('Incomplete adapter stream')
            self.audit.write(request_id, agent, 'chat.text', 'complete', fingerprint,
                             time.monotonic() - started)
            yield completion
        except BaseException:
            self.audit.write(request_id, agent, 'chat.text', 'cancelled' if cancel.is_set() else 'failed',
                             fingerprint, time.monotonic() - started)
            raise
        finally:
            finished.set()
            watcher.join(1)
            with self.lock:
                self.active.pop(request_id, None)


class Handler(LocalHandler):
    def do_GET(self):
        if not self.boundary():
            return
        try:
            if self.path == '/status':
                self.respond(200, self.server.guardian.status())
            else:
                self.respond(404, {'error': 'unknown_route'})
        except (OSError, sqlite3.Error):
            self.respond(503, {'error': 'guardian_unavailable'})

    def do_POST(self):
        if not self.boundary():
            return
        streaming = False
        try:
            data = self.body()
            if self.path == '/stop' and data == {}:
                self.server.guardian.stop()
                self.respond(200, {'stopped': True})
            elif self.path == '/cancel' and set(data) == {'id'}:
                self.server.guardian.cancel(data['id'])
                self.respond(200, {'cancel_requested': True})
            elif self.path == '/authorize-event':
                self.server.guardian.authorize_event(data)
                self.respond(200, {'authorized': True})
            elif self.path == '/authorize-project':
                try:
                    self.server.guardian.authorize_project(data)
                except PermissionError:
                    self.respond(403, {'error': 'operation_denied'})
                else:
                    self.respond(200, {'authorized': True})
            elif self.path == '/dispatch':
                iterator = self.server.guardian.stream(data)
                # First iteration checks authorization and durable audit before headers.
                first = next(iterator)
                self.send_response(200)
                self.send_header('Content-Type', 'application/x-ndjson')
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                streaming = True
                try:
                    self.wfile.write(json.dumps(first).encode() + b'\n')
                    self.wfile.flush()
                    for frame in iterator:
                        self.wfile.write(json.dumps(frame).encode() + b'\n')
                        self.wfile.flush()
                finally:
                    iterator.close()
            else:
                self.server.guardian.audit.write('', '', 'unknown_operation', 'denied')
                self.respond(403, {'error': 'operation_denied'})
        except (ValueError, KeyError, TypeError, StopIteration, RecursionError):
            if not streaming:
                self.respond(400, {'error': 'invalid_request'})
        except OutputLimitError:
            if not streaming:
                self.respond(200, {'type': 'error', 'code': 'output_limit'})
            else:
                try:
                    self.wfile.write(b'{"type":"error","code":"output_limit"}\n')
                    self.wfile.flush()
                except OSError:
                    pass
        except (OSError, PermissionError, TimeoutError, sqlite3.Error, RuntimeError):
            if not streaming:
                self.respond(503, {'error': 'operation_blocked'})
            else:
                try:
                    self.wfile.write(b'{"type":"error","error":"operation_interrupted"}\n')
                except OSError:
                    pass


def serve(guardian, token, port=8781):
    if any(getattr(adapter, 'token', None) == token for adapter in guardian.adapters.values()):
        raise ValueError('Internal and inference credentials must be different')
    server = LocalServer(('127.0.0.1', port), Handler, token)
    server.guardian = guardian
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['serve', 'stop'])
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--token-file', type=Path)
    parser.add_argument('--port', type=int, default=8781)
    parser.add_argument('--proxy-token-file', type=Path)
    parser.add_argument('--identity', type=Path, action='append', default=[])
    parser.add_argument('--residents-file', type=Path)
    args = parser.parse_args()
    if args.command == 'stop':
        (args.data / 'STOP').touch(exist_ok=True)
        return
    if args.token_file is None:
        parser.error('--token-file is required')
    adapters = {}
    if args.proxy_token_file:
        if args.residents_file:
            from mindspace.residents import load_residents
            adapters = {agent: ProxyTextBridge(args.proxy_token_file.read_text().strip(), paths,
                                              resident=agent)
                        for agent, paths in load_residents(args.residents_file).items()}
        else:
            adapters['karen'] = ProxyTextBridge(args.proxy_token_file.read_text().strip(), args.identity)
    elif args.residents_file:
        parser.error('--residents-file requires --proxy-token-file')
    guardian = Guardian(args.data / 'audit.sqlite', args.data / 'STOP', adapters)
    server = serve(guardian, args.token_file.read_text().strip(), args.port)
    try:
        server.serve_forever(poll_interval=.1)
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
