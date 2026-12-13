"""Isolated data plane behind the existing HTTPS gateway; no public TCP listener.

Every browser/operator/reader authorization crosses the separate Guardian socket.
The original loopback preview remains available for isolated development.
"""
import argparse
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
import threading
import time
from urllib.parse import parse_qs, urlsplit
import uuid

from karen_core2.events import EventBus
from karen_core2.event_journal import EventJournal
from mindspace.http_support import LocalServer
from mindspace.storage import Audit
from .rpc import Client
from .server import Handler as PreviewHandler, ASSETS, validate_config
from .store import Store


class RemoteGuard:
    def __init__(self, authority):
        self.authority = authority

    def blocked(self):
        return self.authority.request('latch')['stopped']


class Handler(PreviewHandler):
    def normalize(self):
        if self.path.startswith('/browser/'):
            self.path = self.path[len('/browser'):]

    def authorize(self, operation, **extra):
        if not self.host_valid():
            raise PermissionError('Host mismatch')
        header = self.headers.get('Authorization', '')
        if not header.startswith('Bearer '):
            raise PermissionError('Credential required')
        result = self.server.authority.request(operation, credential=header[7:],
            origin=self.headers.get('Origin'), path=urlsplit(self.path).path, **extra)
        self.cors_origin = self.headers.get('Origin')
        return result

    def do_OPTIONS(self):
        self.normalize()
        try:
            if (not self.host_valid() or self.headers.get('Access-Control-Request-Method') not in {'GET', 'POST'} or
                    not {v.strip().lower() for v in self.headers.get('Access-Control-Request-Headers', '').split(',') if v.strip()} <= {'authorization', 'content-type'}):
                raise PermissionError('Invalid preflight')
            if not self.server.authority.request('origin', origin=self.headers.get('Origin'))['allowed']:
                raise PermissionError('Unknown origin')
            self.cors_origin = self.headers.get('Origin')
            self.respond(200, {})
        except Exception:
            self.respond(403, {'error': 'origin_denied'})

    def do_GET(self):
        self.normalize()
        parsed = urlsplit(self.path)
        static = {'/digital/': ('index.html', 'text/html; charset=utf-8'),
                  '/digital/app.mjs': ('app.mjs', 'text/javascript; charset=utf-8'),
                  '/digital/style.css': ('style.css', 'text/css; charset=utf-8')}
        try:
            if not self.host_valid():
                raise PermissionError('Host mismatch')
            if parsed.path in static and not parsed.query:
                name, mime = static[parsed.path]
                raw = (ASSETS / name).read_bytes()
                if name == 'index.html':
                    raw = raw.replace(b'/digital/', b'/browser/digital/')
                self.respond(200, raw, mime); return
            self.authorize('operator')
            params = parse_qs(parsed.query, strict_parsing=True, max_num_fields=2)
            if any(len(values) != 1 for values in params.values()):
                raise ValueError('Ambiguous parameters')
            if parsed.path == '/api/digital' and set(params) <= {'after', 'query'}:
                result = self.server.store.snapshot(int(params.get('after', ['0'])[0]), params.get('query', [''])[0])
                grants = self.server.policy()['devices']
                for row in result['devices']:
                    grant = grants.get(row['id'], {})
                    row.update({key: grant.get(key) for key in ('label', 'domains', 'scopes', 'expires')})
                    row['connected'] = bool(not row['revoked'] and row['consent'] and grant.get('expires', 0) > time.time()
                        and row['last_sync'] and row['last_sync'] > time.time() - 600)
                result['stopped'] = self.server.guardian.blocked()
                result['integrations'] = {'event_bus': 'service', 'guardian': 'separate_uid_unix_peer',
                    'hindsight': 'document_outbox', 'universal_registry': 'descriptor_only', 'life_observatory': 'digital_panel'}
                result['memory'] = self.server.memory.status()
                from .interest import context
                test_devices = set(self.server.policy().get('test_devices', []))
                personal_devices = [identifier for identifier in grants if identifier not in test_devices]
                analysis = context(self.server.store, '', 'all', facts=self.server.policy().get('context_facts', []), devices=personal_devices)
                result.update({key: analysis[key] for key in ('research', 'recommendations', 'confirmed_purchases', 'cross_context')})
                result['timeline'], result['analysis_sample'] = analysis['sources'], analysis['sample_count']
                for row in result['records']:
                    row['test_data'] = row['device'] in test_devices
            elif parsed.path == '/api/memory-review' and set(params) == {'id'}:
                result = self.server.store.memory_review(str(uuid.UUID(params['id'][0])))
            else:
                self.respond(404, {'error': 'unsupported'}); return
            self.respond(200, result)
        except PermissionError:
            self.respond(403, {'error': 'access_denied'})
        except (ValueError, TypeError, KeyError, RecursionError):
            self.respond(400, {'error': 'invalid_request'})
        except Exception:
            self.respond(503, {'error': 'independent_guardian_or_store_unavailable'})

    def do_POST(self):
        self.normalize()
        try:
            body = self.body()
            store = self.server.store
            if self.path in {'/v1/status', '/v1/consent', '/v1/sync', '/v1/revoke', '/v1/import-progress'}:
                operation = {'/v1/status': 'inspect', '/v1/consent': 'consent', '/v1/sync': 'validate', '/v1/revoke': 'revoke', '/v1/import-progress': 'authorize'}[self.path]
                if self.path == '/v1/status' and body == {}:
                    approved = self.authorize(operation)
                    result = {**store.device(approved['id']), **{k: approved[k] for k in ('consent', 'revoked')},
                        'domains': approved['grant']['domains'], 'scopes': approved['grant']['scopes'],
                        'expires': approved['grant']['expires'], 'policy': 2, 'retention_days': store.retention, 'import_progress': True,
                        **{key: approved[key] for key in ('history_since', 'history_window', 'memory_enabled')}}
                elif self.path == '/v1/consent' and set(body) == {'consent', 'policy', 'history_window', 'memory'} and body['consent'] is True and type(body['policy']) is int and body['policy'] == 2:
                    approved = self.authorize(operation, history_window=body['history_window'], memory=body['memory'])
                    store.consent(approved['id'])
                    result = {key: approved[key] for key in ('consent', 'history_since', 'history_window', 'memory_enabled')}
                elif self.path == '/v1/sync' and set(body) == {'records'}:
                    approved = self.authorize(operation, records=body['records'])
                    result = store.ingest(approved['id'], approved['grant'], approved['records'])
                elif self.path == '/v1/revoke' and body == {'forget': True}:
                    approved = self.authorize(operation); store.revoke(approved['id'], forget=True); result = {'revoked': True}
                elif self.path == '/v1/import-progress' and set(body) == {'progress'}:
                    approved = self.authorize(operation)
                    if 'history' not in approved['grant']['scopes']:
                        raise PermissionError('History permission required')
                    from .progress import normalize
                    progress = normalize(body['progress'], approved['history_since'], time.time())
                    with store.connect() as db:
                        db.execute('INSERT INTO import_progress VALUES(?,?,?) ON CONFLICT(device) DO UPDATE SET payload=excluded.payload,updated=excluded.updated',
                                   (approved['id'], json.dumps(progress), time.time()))
                    result = {'reported': True, 'complete_history_verified': False}
                else:
                    raise ValueError('Invalid device operation')
            elif self.path.startswith('/api/'):
                if self.path == '/api/context':
                    permitted = self.authorize('reader')
                    if set(body) != {'query', 'period'}:
                        raise ValueError('Only a bounded read query is permitted')
                    from .interest import context
                    test_devices = set(self.server.policy().get('test_devices', []))
                    testing = body['query'].startswith('QABrowserIntegration')
                    devices = [identifier for identifier in permitted['devices'] if (identifier in test_devices) == testing]
                    result = context(store, body['query'], body['period'], devices=devices,
                                     facts=self.server.policy().get('context_facts', []))
                    result['memory_documents'] = self.server.memory.references(devices)
                    result['test_data'] = testing
                else:
                    self.authorize('operator')
                    if self.path == '/api/delete' and set(body) == {'id'}:
                        store.delete(str(uuid.UUID(body['id']))); result = {'deleted': True}
                    elif self.path == '/api/correct' and set(body) == {'id', 'title', 'project'}:
                        store.correct(str(uuid.UUID(body['id'])), body['title'], body['project']); result = {'corrected': True}
                    elif self.path == '/api/revoke' and set(body) == {'id'}:
                        identifier = str(uuid.UUID(body['id']))
                        self.authorize('admin-revoke', id=identifier)
                        store.revoke(identifier, forget=True); result = {'revoked': True}
                    elif self.path == '/api/stop' and body == {}:
                        self.authorize('stop'); result = {'stopped': True}
                    elif self.path == '/api/confirm-purchase' and set(body) == {'id', 'confirmed'} and type(body['confirmed']) is bool:
                        store.confirm_purchase(str(uuid.UUID(body['id'])), body['confirmed'])
                        result = {'recorded': body['confirmed'], 'purchase_executed': False, 'source': 'user_confirmation'}
                    else:
                        raise ValueError('Unsupported operator action')
            else:
                self.respond(404, {'error': 'unsupported'}); return
            self.respond(200, result)
        except PermissionError:
            self.respond(403, {'error': 'independent_guardian_denied'})
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            self.respond(400, {'error': 'invalid_or_sensitive_metadata'})
        except Exception:
            self.respond(503, {'error': 'fail_closed'})


class Server(LocalServer):
    def __init__(self, data, policy, socket, port=8081):
        # This listener is private to the existing Docker internal network. No ports are published.
        self.slots = threading.BoundedSemaphore(16)
        ThreadingHTTPServer.__init__(self, ('0.0.0.0', port), Handler)
        self.origin = 'https://192.168.100.115:19443'
        self.data, self.policy_path = Path(data), Path(policy)
        config = self.policy()
        self.authority = Client(socket)
        self.guardian = RemoteGuard(self.authority)
        bus = EventBus()
        self.journal = EventJournal(bus, self.data / 'events.jsonl')
        self.store = Store(self.data / 'digital.sqlite', bus, Audit(self.data / 'app-audit.sqlite'), config['projects'], config['retention_days'], max_records=config.get('max_records', 50000))
        from .memory import Mirror, Transport
        self.memory = Mirror(self.store, self.authority, Transport('/run/browser-memory.key'))
        self.memory_thread = threading.Thread(target=self.memory.run, name='browser-document-memory', daemon=True)
        self.memory_thread.start()
        self.last_cleanup = 0

    def policy(self):
        value = json.loads(self.policy_path.read_text(encoding='utf-8'))
        validate_config({k: value[k] for k in ('devices', 'projects', 'retention_days')})
        return value

    def service_actions(self):
        if time.monotonic() - self.last_cleanup > 60:
            self.last_cleanup = time.monotonic()
            try:
                self.store.cleanup()
            except (OSError, sqlite3.Error):
                pass  # Collection still needs independent authorization and a successful transaction.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--policy', type=Path, required=True)
    parser.add_argument('--socket', type=Path, required=True)
    args = parser.parse_args()
    server = Server(args.data, args.policy, args.socket)
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.memory.stop.set(); server.memory_thread.join(timeout=16)
        server.journal.close(); server.server_close()


if __name__ == '__main__':
    main()
