"""Loopback HTTPS preview. Explicit per-extension grants; never binds the LAN."""
import argparse
import hashlib
import hmac
import json
import math
from pathlib import Path
import re
import secrets
import ssl
import sqlite3
import threading
import time
from urllib.parse import parse_qs, urlsplit
import uuid

from karen_core2.events import EventBus
from karen_core2.event_journal import EventJournal
from mindspace.guardian import Guardian
from mindspace.http_support import LocalHandler, LocalServer
from .privacy import domain, PUBLIC_SCOPE
from .store import Store

ASSETS = Path(__file__).with_name('web')
EXTENSION_ORIGIN = re.compile(r'chrome-extension://[a-p]{32}')


class RateLimited(ValueError):
    pass


class CompanionServer(LocalServer):
    def service_actions(self):
        if time.monotonic() - getattr(self, 'last_cleanup', 0) < 60:
            return
        self.last_cleanup = time.monotonic()
        try:
            self.store.cleanup()
            self.maintenance_failed = False
        except Exception:
            self.maintenance_failed = True


def load_config(path):
    config = json.loads(path.read_text(encoding='utf-8'))
    return validate_config(config)


def validate_config(config):
    if set(config) != {'devices', 'projects', 'retention_days'} or len(config['devices']) > 16:
        raise ValueError('Invalid administrative configuration')
    for identifier, grant in config['devices'].items():
        if (str(uuid.UUID(identifier)) != identifier or set(grant) != {'origin', 'key_hash', 'domains', 'scopes', 'expires', 'label'} or
                not EXTENSION_ORIGIN.fullmatch(grant['origin']) or not re.fullmatch('[0-9a-f]{64}', grant['key_hash']) or
                not isinstance(grant['domains'], list) or not 1 <= len(grant['domains']) <= 32 or
                not isinstance(grant['scopes'], list) or not set(grant['scopes']) <= {'manual', 'history', 'bookmark'} or
                not grant['scopes'] or type(grant['expires']) not in {int, float} or not math.isfinite(grant['expires']) or
                not re.fullmatch('[a-zA-Z0-9 _-]{1,48}', grant['label'])):
            raise ValueError('Invalid device grant')
        for host in grant['domains']:
            if host != PUBLIC_SCOPE:
                domain(host)
    return config


class Handler(LocalHandler):
    def respond(self, status, data, content_type='application/json; charset=utf-8'):
        self.cors_origin = getattr(self, 'cors_origin', None)
        return super().respond(status, data, content_type)

    def end_headers(self):
        if getattr(self, 'cors_origin', None):
            self.send_header('Access-Control-Allow-Origin', self.cors_origin)
            self.send_header('Vary', 'Origin')
            self.send_header('Access-Control-Allow-Headers', 'Authorization, Content-Type')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST')
            self.send_header('Access-Control-Max-Age', '0')
            if self.headers.get('Access-Control-Request-Private-Network') == 'true':
                self.send_header('Access-Control-Allow-Private-Network', 'true')
        super().end_headers()

    def host_valid(self):
        return self.headers.get('Host') == urlsplit(self.server.origin).netloc

    def device(self, require_consent=True):
        if not self.host_valid():
            raise PermissionError('Host denied')
        config = load_config(self.server.data / 'config.json')
        auth = self.headers.get('Authorization', '')
        fingerprint = hashlib.sha256(auth.removeprefix('Bearer ').encode()).hexdigest()
        origin = self.headers.get('Origin')
        for identifier, grant in config['devices'].items():
            if (auth.startswith('Bearer ') and hmac.compare_digest(fingerprint, grant['key_hash']) and
                    origin == grant['origin'] and time.time() < grant['expires']):
                self.cors_origin = origin
                state = self.server.store.device(identifier)
                if state['revoked'] or getattr(self.server, 'maintenance_failed', False) or self.server.guardian.blocked() or (require_consent and not state['consent']):
                    raise PermissionError('Device stopped or consent missing')
                if self.path == '/v1/sync':
                    with self.server.rate_lock:
                        recent = [at for at in self.server.rates.get(identifier, []) if at > time.monotonic() - 60]
                        if len(recent) >= 6:
                            raise RateLimited('Six batches per minute')
                        self.server.rates[identifier] = [*recent, time.monotonic()]
                # Audit failure must block collection, not silently degrade to prompts.
                self.server.guardian.audit.write('', identifier, 'browser.authorize', 'permitted')
                return identifier, grant
        raise PermissionError('Device authentication failed')

    def operator(self):
        auth = self.headers.get('Authorization', '')
        return (self.host_valid() and self.headers.get('Origin') in {None, self.server.origin} and
                auth.startswith('Bearer ') and hmac.compare_digest(hashlib.sha256(auth[7:].encode()).digest(), self.server.token_hash))

    def do_OPTIONS(self):
        try:
            config = load_config(self.server.data / 'config.json')
            origin = self.headers.get('Origin')
            if not self.host_valid() or origin not in {g['origin'] for g in config['devices'].values()}:
                raise PermissionError('Origin denied')
            if self.headers.get('Access-Control-Request-Method') not in {'GET', 'POST'}:
                raise PermissionError('Method denied')
            requested = {v.strip().lower() for v in self.headers.get('Access-Control-Request-Headers', '').split(',') if v.strip()}
            if not requested <= {'authorization', 'content-type'}:
                raise PermissionError('Header denied')
            self.cors_origin = origin
            self.respond(200, {})
        except (ValueError, OSError, PermissionError):
            self.respond(403, {'error': 'origin_denied'})

    def do_GET(self):
        parsed = urlsplit(self.path)
        static = {'/digital': ('index.html', 'text/html; charset=utf-8'), '/digital/': ('index.html', 'text/html; charset=utf-8'),
                  '/digital/app.mjs': ('app.mjs', 'text/javascript; charset=utf-8'), '/digital/style.css': ('style.css', 'text/css; charset=utf-8')}
        try:
            if not self.host_valid():
                raise PermissionError('Host denied')
            if parsed.path in static and not parsed.query:
                name, mime = static[parsed.path]
                self.respond(200, (ASSETS / name).read_bytes(), mime)
                return
            if parsed.path == '/v1/status' and not parsed.query:
                identifier, grant = self.device(require_consent=False)
                self.respond(200, {**self.server.store.device(identifier),
                    'domains': grant['domains'], 'scopes': grant['scopes'], 'expires': grant['expires'],
                    'label': grant['label'], 'policy': 1})
                return
            if not self.operator():
                raise PermissionError('Operator authentication required')
            params = parse_qs(parsed.query, strict_parsing=True, max_num_fields=2)
            if any(len(v) != 1 for v in params.values()):
                raise ValueError('Ambiguous parameters')
            if parsed.path == '/api/digital' and set(params) <= {'after', 'query'}:
                result = self.server.store.snapshot(int(params.get('after', ['0'])[0]), params.get('query', [''])[0])
                grants = load_config(self.server.data / 'config.json')['devices']
                for row in result['devices']:
                    grant = grants.get(row['id'], {})
                    row.update({k: grant.get(k) for k in ('label', 'domains', 'scopes', 'expires')})
                    row['connected'] = bool(not row['revoked'] and row['consent'] and
                        grant.get('expires', 0) > time.time() and row['last_sync'] and row['last_sync'] > time.time() - 600)
                result['integrations'] = {'event_bus': 'local', 'guardian': 'local_preview',
                    'hindsight': 'review_export_only', 'universal_registry': 'not_located', 'life_observatory': 'mountable_panel'}
                result['stopped'] = self.server.guardian.blocked()
            elif parsed.path == '/api/memory-review' and set(params) == {'id'}:
                result = self.server.store.memory_review(str(uuid.UUID(params['id'][0])))
            else:
                self.respond(404, {'error': 'unsupported'}); return
            self.respond(200, result)
        except PermissionError:
            self.respond(403, {'error': 'access_denied'})
        except (ValueError, TypeError, KeyError, RecursionError):
            self.respond(400, {'error': 'invalid_request'})
        except (OSError, RuntimeError, sqlite3.Error):
            self.respond(503, {'error': 'unavailable'})

    def do_POST(self):
        try:
            if self.path.startswith('/v1/'):
                identifier, grant = self.device(require_consent=self.path not in {'/v1/consent', '/v1/status'})
                body = self.body()
                if self.path == '/v1/status' and body == {}:
                    result = {**self.server.store.device(identifier), 'domains': grant['domains'],
                              'scopes': grant['scopes'], 'expires': grant['expires'], 'policy': 1}
                elif self.path == '/v1/consent' and set(body) == {'consent', 'policy'} and body['consent'] is True and type(body['policy']) is int and body['policy'] == 1:
                    self.server.store.consent(identifier); result = {'consent': True}
                elif self.path == '/v1/sync' and set(body) == {'records'}:
                    result = self.server.store.ingest(identifier, grant, body['records'])
                elif self.path == '/v1/revoke' and body == {'forget': True}:
                    self.server.store.revoke(identifier, forget=True); result = {'revoked': True}
                else:
                    raise ValueError('Unsupported operation')
            elif self.path.startswith('/api/') and self.operator():
                body = self.body()
                if self.path == '/api/delete' and set(body) == {'id'}:
                    self.server.store.delete(str(uuid.UUID(body['id']))); result = {'deleted': True}
                elif self.path == '/api/correct' and set(body) == {'id', 'title', 'project'}:
                    self.server.store.correct(str(uuid.UUID(body['id'])), body['title'], body['project']); result = {'corrected': True}
                elif self.path == '/api/revoke' and set(body) == {'id'}:
                    self.server.store.revoke(str(uuid.UUID(body['id'])), forget=True); result = {'revoked': True}
                elif self.path == '/api/stop' and body == {}:
                    self.server.guardian.stop(); result = {'stopped': True}
                else:
                    raise ValueError('Unsupported operation')
            else:
                raise PermissionError('Denied')
            self.respond(200, result)
        except PermissionError:
            self.respond(403, {'error': 'access_denied'})
        except RateLimited:
            self.respond(429, {'error': 'rate_limited'})
        except (ValueError, TypeError, KeyError, RecursionError, AttributeError):
            self.respond(400, {'error': 'invalid_or_sensitive_metadata'})
        except Exception:
            # No private payload or exception detail in access logs or response.
            self.respond(503, {'error': 'fail_closed'})


def make_server(data, port, cert, key):
    data = Path(data)
    config = load_config(data / 'config.json')
    token = (data / 'operator.key').read_text(encoding='utf-8').strip()
    server = CompanionServer(('127.0.0.1', port), Handler, token)
    server.origin = 'https://127.0.0.1:' + str(server.server_port)
    server.data = data
    server.rate_lock, server.rates = threading.Lock(), {}
    server.guardian = Guardian(data / 'audit.sqlite', data / 'STOP')
    bus = EventBus()
    server.journal = EventJournal(bus, data / 'events.jsonl')
    server.store = Store(data / 'digital.sqlite', bus, server.guardian.audit, config['projects'], config['retention_days'])
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, required=True)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('init')
    grant = sub.add_parser('grant-device')
    grant.add_argument('--extension-id', required=True)
    grant.add_argument('--domain', action='append', required=True)
    grant.add_argument('--scope', action='append', choices=['manual', 'history', 'bookmark'], default=[])
    grant.add_argument('--label', default='Desktop browser')
    serve = sub.add_parser('serve')
    serve.add_argument('--cert-file', type=Path, required=True)
    serve.add_argument('--key-file', type=Path, required=True)
    serve.add_argument('--port', type=int, default=8794)
    sub.add_parser('stop')
    args = parser.parse_args()
    data = args.data_dir.resolve()
    if args.command == 'init':
        data.mkdir(mode=0o700, parents=True, exist_ok=True)
        if (data / 'config.json').exists() or (data / 'operator.key').exists():
            parser.error('Existing configuration preserved; use a separate private directory')
        (data / 'config.json').write_text(json.dumps({'devices': {}, 'projects': [], 'retention_days': 14}), encoding='utf-8')
        (data / 'operator.key').write_text(secrets.token_urlsafe(40), encoding='utf-8')
        for path in [data / 'config.json', data / 'operator.key']:
            path.chmod(0o600)
        print('Private preview initialized; collection remains disabled.')
    elif args.command == 'grant-device':
        config = load_config(data / 'config.json')
        origin = 'chrome-extension://' + args.extension_id
        if not EXTENSION_ORIGIN.fullmatch(origin):
            parser.error('Invalid extension ID')
        for host in args.domain:
            domain(host)
        identifier, token = str(uuid.uuid4()), secrets.token_urlsafe(40)
        config['devices'][identifier] = {'origin': origin, 'key_hash': hashlib.sha256(token.encode()).hexdigest(),
            'domains': sorted(set(args.domain)), 'scopes': sorted(set(args.scope or ['manual'])),
            'expires': time.time() + 7 * 86400, 'label': args.label}
        validate_config(config)
        (data / 'config.json').write_text(json.dumps(config, indent=2), encoding='utf-8')
        load_config(data / 'config.json')
        pairing = data / ('pairing-' + identifier + '.json')
        pairing.write_text(json.dumps({'device': identifier, 'key': token, 'endpoint': 'https://127.0.0.1:8794'}, indent=2), encoding='utf-8')
        pairing.chmod(0o600)
        print('Scoped pairing written to ' + str(pairing) + '; browser consent still required.')
    elif args.command == 'stop':
        (data / 'STOP').touch(exist_ok=True)
        print('Collection stopped independently of frontend and inference.')
    else:
        server = make_server(data, args.port, args.cert_file, args.key_file)
        print(server.origin + '/digital/', flush=True)
        try:
            server.serve_forever()
        finally:
            server.journal.close(); server.server_close()


if __name__ == '__main__':
    main()
