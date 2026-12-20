"""Persistent world and authenticated 2D client. Guardian is a separate service.

No scheduler is started. Agent-to-agent envelopes are recorded, never autonomously
executed. Only an authenticated operator can request one agent's text inference.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hmac
import http.client
import json
from pathlib import Path
import sqlite3
import threading
import time
from urllib.parse import parse_qs, urlsplit

from .devices import Devices
from .executor import ServerExecutor
from .finance_demo import project_view, run_demo
from .finance_exports import comparison
from .http_support import LocalHandler, LocalServer
from .integrations import catalogue
from .meetings import create_meeting
from . import personal_plan
from .personal_turn import handle_turn
from .projects import ProjectConflict, Projects, validate_command
from .registry import load_registry
from .storage import World


class GuardianClient:
    def __init__(self, token, port=8781):
        if not isinstance(token, str) or len(token) < 32 or type(port) is not int or not 1 <= port <= 65535:
            raise ValueError('Invalid Guardian connection')
        self.token, self.port = token, port

    def request(self, route, payload=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=135 if route == '/dispatch' else 3)
        try:
            connection.request('GET' if payload is None else 'POST', route,
                               None if payload is None else json.dumps(payload),
                               {'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json'})
            response = connection.getresponse()
            if route == '/authorize-project' and response.status == 403:
                raise PermissionError('Guardian denied the project command')
            if response.status != 200:
                raise ConnectionError('Guardian denied or unavailable')
            total = 0
            while True:
                line = response.readline(65537)
                if not line:
                    break
                total += len(line)
                if len(line) > 65536 or total > 256000:
                    raise ValueError('Excessive Guardian response')
                yield json.loads(line)
        finally:
            connection.close()

    def status(self):
        return next(self.request('/status'))


class Core:
    def __init__(self, data, guardian, library=None, executor_node=None):
        from mindspace.library import LibraryCatalog, ProjectArchive
        self.world = World(data)
        self.projects = Projects(data)
        self.devices = Devices(data)
        self.library = library if library is not None else LibraryCatalog.from_environment(archive=ProjectArchive(data))
        self.guardian = guardian
        self.registry = load_registry()
        self.workers = ThreadPoolExecutor(max_workers=8, thread_name_prefix='mindspace-chat')
        self.lock = threading.Lock()
        self.executor = ServerExecutor(self, executor_node) if executor_node else None

    def snapshot(self):
        try:
            status = self.guardian.status()
            status['online'] = True
        except (OSError, ValueError, StopIteration):
            status = {'online': False, 'stopped': True, 'configured_adapters': [], 'active': [],
                      'audit': [], 'suspended': [], 'autonomy': False, 'tools_enabled': False}
        locations = self.world.locations()
        agents = []
        for original in self.registry['agents']:
            agent = dict(original)
            agent['room'] = locations.get(agent['id'], agent['room'])
            configured = agent['id'] in status['configured_adapters']
            agent['state'] = ('suspended' if status['stopped'] or agent['id'] in status['suspended'] else
                              'configured' if configured else 'disconnected')
            agent['can_chat'] = configured and agent['state'] != 'suspended' and status['online']
            agents.append(agent)
        live = set(status['active']) if status['online'] and not status['stopped'] else set()
        active_jobs = [job for job in self.world.active_jobs() if job['id'] in live]
        execution = None
        if self.executor is not None:
            execution = self.executor.status()
            if execution['online'] and not execution['revoked']:
                active_jobs.extend(self.executor.active(live))
        return {'schema': 1, 'agents': agents, 'rooms': self.registry['rooms'], 'guardian': status,
                'active_jobs': active_jobs, 'execution': execution,
                'events': self.world.events(), 'autonomy_enabled': False,
                'integration_notice': 'Puente de texto limitado. Memorias operativas, voces y herramientas '
                                      'continúan en sus aplicaciones originales.'}

    def execution_telemetry(self):
        snapshot = self.snapshot()
        executor = snapshot['execution']
        counts = {state: 0 for state in ('observed', 'offline', 'stale', 'unverified')}
        for device in self.devices.list():
            counts[device['availability']] += 1
        return {
            'schema': 1, **self.projects.counts(),
            'node': executor['node'] if executor and executor['online'] else None,
            'revoked': bool(executor and executor['revoked']),
            'guardian': snapshot['guardian']['online'] and not snapshot['guardian']['stopped'],
            'devices': counts,
            'active': sorted({job['agent'] for job in snapshot['active_jobs'] if job.get('activity') == 'resident.text'}),
        }

    def submit(self, data):
        if set(data) != {'id', 'agent', 'text'}:
            raise ValueError('Invalid chat fields')
        with self.lock:
            job, created = self.world.submit(data['id'], data['agent'], data['text'])
            if created:
                self.workers.submit(self.run, job)
        return job

    def apply_project(self, data):
        validate_command(data)
        authorization = next(self.guardian.request('/authorize-project', data))
        if authorization.get('authorized') is not True:
            raise PermissionError('Project command denied by Guardian')
        return self.projects.apply(data)

    def run(self, job):
        answer, metrics, complete, last_write = '', {}, False, 0
        request_id = job['id']
        try:
            self.world.update(request_id, 'running')
            history = self.world.context(job['agent'], job['created'])
            for frame in self.guardian.request('/dispatch', {
                    'id': request_id, 'agent': job['agent'], 'text': job['prompt'], 'history': history}):
                if frame.get('type') == 'text':
                    answer += frame['text']
                    if len(answer) > 16000:
                        raise ValueError('Output budget exceeded')
                    if time.monotonic() - last_write >= .25:
                        self.world.update(request_id, 'running', answer)
                        last_write = time.monotonic()
                elif frame.get('type') == 'done':
                    metrics, complete = frame.get('metrics', {}), True
                else:
                    raise ConnectionError('Interrupted Guardian stream')
            if not complete:
                raise ConnectionError('Incomplete Guardian stream')
            self.world.update(request_id, 'complete', answer, metrics)
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
            self.world.update(request_id, 'failed', answer, {'error': 'guardian_or_adapter_unavailable'})

    def close(self):
        if self.executor is not None:
            self.executor.close()
        self.workers.shutdown(wait=True)


class Handler(LocalHandler):
    def do_GET(self):
        path = urlsplit(self.path)
        static = {'/': ('index.html', 'text/html; charset=utf-8'),
                  '/v4': ('v4.html', 'text/html; charset=utf-8'),
                  '/v4.html': ('v4.html', 'text/html; charset=utf-8'),
                  '/workspace': ('workspace.html', 'text/html; charset=utf-8'),
                  '/workspace.css': ('workspace.css', 'text/css; charset=utf-8'),
                  '/workspace.mjs': ('workspace.mjs', 'text/javascript; charset=utf-8'),
                  '/v4.css': ('v4.css', 'text/css; charset=utf-8'),
                  '/v4.mjs': ('v4.mjs', 'text/javascript; charset=utf-8'),
                  '/v4-library-art.mjs': ('v4-library-art.mjs', 'text/javascript; charset=utf-8'),
                  '/v4-library-ui.mjs': ('v4-library-ui.mjs', 'text/javascript; charset=utf-8'),
                  '/v4-world.mjs': ('v4-world.mjs', 'text/javascript; charset=utf-8'),
                  '/v4-art.mjs': ('v4-art.mjs', 'text/javascript; charset=utf-8'),
                  '/v4-visuals.mjs': ('v4-visuals.mjs', 'text/javascript; charset=utf-8'),
                  '/art/residence-v4.png': ('art/residence-v4.png', 'image/png'),
                  '/art/characters-v4.png': ('art/characters-v4.png', 'image/png'),
                  '/art/expressions-v4.png': ('art/expressions-v4.png', 'image/png'),
                  '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
                  '/style.css': ('style.css', 'text/css; charset=utf-8')}
        if path.path in static:
            if self.boundary(authenticated=False):
                name, mime = static[path.path]
                self.respond(200, (Path(__file__).parent / 'web' / name).read_bytes(), mime)
            return
        if path.path == '/api/execution/telemetry' and not path.query:
            if not self.boundary(authenticated=False):
                return
            expected = getattr(self.server, 'observer_token', None)
            supplied = self.headers.get('Authorization', '').encode()
            if expected is None or not hmac.compare_digest(supplied, b'Bearer ' + expected):
                self.respond(401, {'error': 'authentication_required'})
                return
            try:
                self.respond(200, self.server.core.execution_telemetry())
            except (OSError, ValueError, sqlite3.Error):
                self.respond(503, {'error': 'execution_telemetry_unavailable'})
            return
        if not self.boundary():
            return
        try:
            if path.path in {'/api/library', '/api/library/preview'}:
                query = parse_qs(path.query, keep_blank_values=True, strict_parsing=True)
                expected = {'source', 'id'} if path.path.endswith('/preview') else {'source', 'q', 'offset'}
                if set(query) != expected or any(len(values) != 1 for values in query.values()):
                    raise ValueError('Invalid catalogue parameters')
                if path.path.endswith('/preview'):
                    self.respond(200, self.server.core.library.preview(query['source'][0], query['id'][0]))
                else:
                    self.respond(200, self.server.core.library.search(query['source'][0], query['q'][0], int(query['offset'][0])))
            elif path.path == '/api/replica':
                from mindspace.replication import conversation_page
                query = parse_qs(path.query, strict_parsing=True)
                if set(query) != {'offset', 'limit'} or any(len(v) != 1 for v in query.values()):
                    raise ValueError('Invalid replica parameters')
                page = conversation_page(self.server.core.world, int(query['offset'][0]), int(query['limit'][0]))
                if self.headers.get('If-None-Match') == page['etag']:
                    self.respond(304, b'')
                else:
                    self.respond(200, page)
            elif path.path == '/api/snapshot':
                self.respond(200, self.server.core.snapshot())
            elif path.path == '/api/projects' and not path.query:
                self.respond(200, {'projects': self.server.core.projects.recent()})
            elif path.path == '/api/devices' and not path.query:
                self.respond(200, {'devices': self.server.core.devices.list()})
            elif path.path == '/api/integrations' and not path.query:
                self.respond(200, {'integrations': catalogue()})
            elif path.path == '/api/project':
                query = parse_qs(path.query, strict_parsing=True)
                if set(query) != {'id'} or len(query['id']) != 1:
                    raise ValueError('Invalid query')
                project = self.server.core.projects.read(query['id'][0])
                if project is None:
                    self.respond(404, {'error': 'unknown_project'})
                else:
                    result = project_view(project)
                    if self.server.core.executor is not None:
                        result['executions'] = self.server.core.executor.runs(project['id'])
                    self.respond(200, result)
            elif path.path == '/api/project/report':
                query = parse_qs(path.query, strict_parsing=True)
                if set(query) != {'id', 'format'} or any(len(values) != 1 for values in query.values()):
                    raise ValueError('Invalid report query')
                project = self.server.core.projects.read(query['id'][0])
                if project is None:
                    self.respond(404, {'error': 'unknown_project'})
                else:
                    try:
                        report, content_type = comparison(project, query['format'][0])
                    except (ImportError, TypeError):
                        self.respond(503, {'error': 'report_format_unavailable'})
                    else:
                        self.respond(200, report, content_type)
            elif path.path == '/api/history':
                query = parse_qs(path.query, strict_parsing=True)
                if set(query) != {'agent'} or len(query['agent']) != 1:
                    raise ValueError('Invalid query')
                self.respond(200, self.server.core.world.history(query['agent'][0]))
            elif path.path == '/api/export':
                self.respond(200, self.server.core.world.export())
            else:
                self.respond(404, {'error': 'unknown_route'})
        except PermissionError:
            self.respond(403, {'error': 'source_access_denied'})
        except (ValueError, KeyError, TypeError):
            self.respond(400, {'error': 'invalid_request'})
        except (OSError, sqlite3.Error):
            self.respond(503, {'error': 'storage_unavailable'})

    def do_POST(self):
        if not self.boundary():
            return
        try:
            data = self.body()
            core = self.server.core
            if self.path == '/api/chat':
                self.respond(202, core.submit(data))
            elif self.path == '/api/cancel' and set(data) == {'id'}:
                list(core.guardian.request('/cancel', data))
                core.world.cancel(data['id'])
                self.respond(200, {'cancel_requested': True})
            elif self.path == '/api/stop' and data == {}:
                list(core.guardian.request('/stop', {}))
                self.respond(200, {'stopped': True})
            elif self.path == '/api/presence' and set(data) == {'agent', 'room'}:
                core.world.move(data['agent'], data['room'], {r['id'] for r in core.registry['rooms']})
                self.respond(200, {'saved': True, 'visual_only': True})
            elif self.path == '/api/message':
                # Operator relay only. No automatic dispatch or external destination.
                list(core.guardian.request('/authorize-event', data))
                created = core.world.publish(data)
                self.respond(201 if created else 200, {'recorded': True, 'delivered': False})
            elif self.path == '/api/project':
                if data.get('action') == 'release':
                    raise PermissionError('Only the executor can release an execution claim')
                created = core.apply_project(data)
                self.respond(201 if created else 200, {'recorded': True})
            elif self.path == '/api/workspace/demo':
                self.respond(200, run_demo(core, data))
            elif self.path == '/api/meeting':
                self.respond(200, create_meeting(core, data))
            elif self.path == '/api/plan/preview' and set(data) == {'text'}:
                self.respond(200, personal_plan.preview(core, data['text']))
            elif self.path == '/api/plan':
                self.respond(200, personal_plan.save(core, data))
            elif self.path == '/api/personal/turn':
                self.respond(200, handle_turn(core, data))
            elif self.path == '/api/devices':
                guard = core.guardian.status()
                if guard['stopped']:
                    raise PermissionError('Guardian stopped')
                if data == {'action': 'observe-local'}:
                    self.respond(200, {'id': core.devices.observe_local()})
                elif set(data) == {'action', 'observation'} and data['action'] == 'observe-proxmox':
                    if not isinstance(data['observation'], dict):
                        raise ValueError('Invalid Proxmox observation')
                    self.respond(200, {'id': core.devices.observe_proxmox(data['observation'])})
                elif set(data) == {'action', 'device'} and data['action'] == 'register':
                    if not isinstance(data['device'], dict):
                        raise ValueError('Invalid device declaration')
                    try:
                        core.devices.register(data['device'])
                    except sqlite3.IntegrityError as exc:
                        raise ProjectConflict('Device identifier already registered') from exc
                    self.respond(201, {'registered': True})
                else:
                    raise ValueError('Invalid device operation')
            elif self.path == '/api/execution' and core.executor is not None:
                created = core.executor.enqueue(data)
                self.respond(202 if created else 200, {'queued': True})
            elif self.path == '/api/execution/revoke' and core.executor is not None and data == {}:
                core.executor.revoke()
                self.respond(200, {'revoked': True})
            else:
                self.respond(403, {'error': 'operation_denied'})
        except ProjectConflict:
            self.respond(409, {'error': 'project_state_conflict'})
        except PermissionError:
            self.respond(403, {'error': 'operation_denied'})
        except (ValueError, KeyError, TypeError, RecursionError):
            self.respond(400, {'error': 'invalid_request'})
        except TimeoutError:
            self.respond(429, {'error': 'budget_exceeded'})
        except (OSError, sqlite3.Error, StopIteration):
            self.respond(503, {'error': 'guardian_or_storage_unavailable'})


def serve(core, token, port=8780, observer_token=None):
    if token == core.guardian.token:
        raise ValueError('Operator and internal credentials must be different')
    if observer_token is not None and (not isinstance(observer_token, str) or len(observer_token) < 32 or
                                       observer_token in {token, core.guardian.token}):
        raise ValueError('Observer requires its own credential')
    server = LocalServer(('127.0.0.1', port), Handler, token)
    server.core = core
    server.observer_token = observer_token.encode() if observer_token else None
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--token-file', type=Path, required=True)
    parser.add_argument('--guardian-token-file', type=Path, required=True)
    parser.add_argument('--guardian-port', type=int, default=8781)
    parser.add_argument('--port', type=int, default=8780)
    parser.add_argument('--executor-node', help='Opt-in local Guardian-backed text executor')
    parser.add_argument('--observer-token-file', type=Path)
    args = parser.parse_args()
    core = Core(args.data / 'world.sqlite', GuardianClient(args.guardian_token_file.read_text().strip(),
                                                        args.guardian_port), executor_node=args.executor_node)
    observer = args.observer_token_file.read_text().strip() if args.observer_token_file else None
    server = serve(core, args.token_file.read_text().strip(), args.port, observer)
    try:
        server.serve_forever(poll_interval=.1)
    finally:
        server.server_close()
        core.close()


if __name__ == '__main__':
    main()
