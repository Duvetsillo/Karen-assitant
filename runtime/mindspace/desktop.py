"""PC client of the authoritative server: durable text outbox and read-only history replica."""
import argparse
from contextlib import closing
import http.client
import json
import sqlite3
from pathlib import Path
import threading
import time
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

from .core import Handler as CoreHandler
from .http_support import LocalServer
from .library import LibraryCatalog
from .replication import Replica
from .registry import load_registry


class RemoteFailure(OSError):
    def __init__(self, status=503):
        self.status = status
        super().__init__('Server transport unavailable')


class Remote:
    def __init__(self, token, port=8780):
        if not isinstance(token, str) or len(token) < 32 or type(port) is not int or not 1 <= port <= 65535:
            raise ValueError('Invalid fixed loopback transport')
        self.token, self.port = token, port

    def request(self, path, data=None, etag=None):
        allowed = {'/api/snapshot', '/api/history', '/api/replica', '/api/export',
                   '/api/chat', '/api/cancel', '/api/stop', '/api/presence', '/api/message'}
        parsed = urlsplit(path)
        if parsed.scheme or parsed.netloc or parsed.path not in allowed:
            raise ValueError('Unregistered server route')
        headers = {'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json'}
        if etag:
            headers['If-None-Match'] = etag
        with closing(http.client.HTTPConnection('127.0.0.1', self.port, timeout=8)) as connection:
            connection.request('GET' if data is None else 'POST', path,
                               None if data is None else json.dumps(data), headers)
            response = connection.getresponse()
            if response.status == 304:
                return None
            if not 200 <= response.status < 300:
                raise RemoteFailure(response.status if response.status in {400, 401, 403, 429} else 503)
            content = response.read(2 * 1024 * 1024 + 1)
            if len(content) > 2 * 1024 * 1024:
                raise RemoteFailure()
            return json.loads(content)


class Desktop:
    def __init__(self, data, remote):
        self.data, self.remote = Path(data), remote
        self.replica = Replica(self.data / 'conversations.sqlite')
        self.library = LibraryCatalog.from_environment()
        self.transfer_lock = threading.Lock()
        self.stopped = threading.Event()
        self.cached = None
        self.registry = load_registry()
        self.last_sync, self.last_error = None, None
        self.worker = threading.Thread(target=self.run, daemon=True)

    def snapshot(self):
        try:
            value = self.remote.request('/api/snapshot')
            if not isinstance(value, dict) or not isinstance(value.get('agents'), list):
                raise RemoteFailure()
            self.cached = value
            return {**value, 'replica': self.status()}
        except (OSError, ValueError):
            value = json.loads(json.dumps(self.cached)) if self.cached else {
                'schema': 1, 'agents': [dict(a) for a in self.registry['agents']],
                'rooms': self.registry['rooms'], 'integration_notice': ''}
            value.update(guardian={'online': False, 'stopped': True, 'active': [], 'suspended': [],
                                   'configured_adapters': [], 'audit': []},
                         active_jobs=[], events=[], autonomy_enabled=False, replica=self.status())
            for agent in value['agents']:
                agent.update(state='disconnected', can_chat=False)
            value['integration_notice'] = 'Servidor no disponible. Historial local de solo lectura; mensajes pendientes conservados.'
            return value

    def status(self):
        counts = self.replica.counts()
        return {'last_sync': self.last_sync, 'last_error': self.last_error,
                'pending': counts.get('queued', 0), 'conflicts': counts.get('conflict', 0), 'server_authority': True,
                'local_stop': (self.data / 'STOP').exists()}

    def flush(self):
        if (self.data / 'STOP').exists() or not self.transfer_lock.acquire(blocking=False):
            return
        try:
            for row in self.replica.pending():
                try:
                    if row['cancel_requested']:
                        self.remote.request('/api/cancel', {'id': row['id']})
                        self.replica.mark(row['id'], 'cancelled')
                        continue
                    self.replica.attempt(row['id'])
                    job = self.remote.request('/api/chat', {'id': row['id'], 'agent': row['agent'], 'text': row['text']})
                    self.replica.receive([job])
                    self.replica.mark(row['id'], 'acked')
                except RemoteFailure as exc:
                    if exc.status in {400, 403}:
                        self.replica.mark(row['id'], 'conflict', 'server_rejected')
                        continue
                    raise
        finally:
            self.transfer_lock.release()

    def sync(self):
        self.flush()
        offset = 0
        # Bound every cycle. No copies/deletes of the source DB, credentials or notes.
        for _ in range(40):
            cached = self.replica.page(offset)
            page = self.remote.request('/api/replica?offset=' + str(offset) + '&limit=25', etag=cached['etag'] if cached else None)
            if page is None:
                next_offset = cached['next_offset']
            else:
                if (not isinstance(page, dict) or set(page) != {'schema', 'rows', 'next', 'etag'} or
                        page['schema'] != 1 or not isinstance(page['etag'], str) or len(page['etag']) != 64 or
                        (page['next'] is not None and page['next'] != offset + 25)):
                    raise ValueError('Invalid replica page')
                self.replica.receive(page['rows'], (offset, page['etag'], page['next']))
                next_offset = page['next']
            if next_offset is None:
                break
            offset = next_offset
        self.last_sync, self.last_error = time.time(), None

    def history(self, agent):
        try:
            from urllib.parse import urlencode
            rows = self.remote.request('/api/history?' + urlencode({'agent': agent}))
            self.replica.receive(rows)
        except (OSError, ValueError):
            self.last_error = 'server_unavailable'
        return self.replica.history(agent)

    def run(self):
        while not self.stopped.is_set():
            try:
                self.sync()
            except (OSError, ValueError, sqlite3.Error):
                self.last_error = 'sync_unavailable'
            self.stopped.wait(15)

    def close(self):
        self.stopped.set()
        if self.worker.is_alive():
            self.worker.join(2)


class Handler(CoreHandler):
    def do_GET(self):
        path = urlsplit(self.path)
        if not path.path.startswith('/api/') or path.path.startswith('/api/library'):
            return super().do_GET()
        if not self.boundary():
            return
        try:
            client = self.server.desktop
            if path.path == '/api/snapshot' and not path.query:
                self.respond(200, client.snapshot())
            elif path.path == '/api/history':
                query = parse_qs(path.query, strict_parsing=True)
                if set(query) != {'agent'} or len(query['agent']) != 1:
                    raise ValueError('Invalid history')
                self.respond(200, client.history(query['agent'][0]))
            elif path.path == '/api/sync-status' and not path.query:
                self.respond(200, client.status())
            elif path.path == '/api/export' and not path.query:
                self.respond(200, client.remote.request('/api/export'))
            else:
                self.respond(403, {'error': 'operation_denied'})
        except (ValueError, KeyError, TypeError):
            self.respond(400, {'error': 'invalid_request'})
        except (OSError, sqlite3.Error):
            self.respond(503, {'error': 'server_unavailable'})

    def do_POST(self):
        if not self.boundary():
            return
        try:
            data, client = self.body(), self.server.desktop
            if self.path == '/api/chat':
                job = client.replica.enqueue(data)
                try:
                    client.flush()
                    job = next((r for r in client.replica.history(data['agent']) if r['id'] == data['id']), job)
                except OSError:
                    pass  # The accepted UUID stays durable; no synthetic reply.
                self.respond(202, job)
            elif self.path == '/api/cancel' and set(data) == {'id'}:
                local = client.replica.cancel(data['id'])
                if not local:
                    client.remote.request('/api/cancel', data)
                self.respond(200, {'cancel_requested': True})
            elif self.path == '/api/stop' and data == {}:
                (client.data / 'STOP').touch()
                client.replica.cancel_pending()
                self.respond(200, client.remote.request('/api/stop', {}))
            elif self.path in {'/api/presence', '/api/message'}:
                self.respond(200, client.remote.request(self.path, data))
            else:
                self.respond(403, {'error': 'operation_denied'})
        except (ValueError, KeyError, TypeError):
            self.respond(400, {'error': 'invalid_request'})
        except TimeoutError:
            self.respond(429, {'error': 'queue_full'})
        except (OSError, sqlite3.Error):
            self.respond(503, {'error': 'server_unavailable'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--token-file', type=Path, required=True)
    parser.add_argument('--server-token-file', type=Path, required=True)
    parser.add_argument('--port', type=int, default=8788)
    parser.add_argument('--server-port', type=int, default=8780)
    args = parser.parse_args()
    local, remote = args.token_file.read_text().strip(), args.server_token_file.read_text().strip()
    if local == remote:
        parser.error('Local and server credentials must be distinct')
    if args.data.is_symlink() or not args.data.is_dir():
        parser.error('Create a private local data directory first')
    desktop = Desktop(args.data, Remote(remote, args.server_port))
    server = LocalServer(('127.0.0.1', args.port), Handler, local)
    server.desktop, server.core = desktop, SimpleNamespace(library=desktop.library)
    desktop.worker.start()
    try:
        print(f'Mindspace PC: http://127.0.0.1:{args.port}/v4', flush=True)
        server.serve_forever()
    finally:
        server.server_close()
        desktop.close()


if __name__ == '__main__':
    main()
