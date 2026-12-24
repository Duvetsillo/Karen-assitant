"""Authenticated per-bank boundary. The upstream operator key never reaches agents."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
import os
from pathlib import Path
import time
import uuid
import urllib.error
import urllib.request

from .guard import BANKS, checked_text, retain_item


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)
        self.started, self.principal = time.monotonic(), None
        self.bank, self.action = None, None
        self.correlation = str(uuid.uuid4())

    def log_message(self, *args):
        pass

    def reply(self, code, value):
        activity = getattr(self.server, 'activity', None)
        if activity is not None:
            nodes = getattr(self, 'activity_nodes', [row.get('id') for row in value.get('results', []) if isinstance(row, dict)])
            if self.action == 'read' and value.get('id'):
                nodes = [value['id']]
            activity.record(self.principal, self.bank, self.action, getattr(self, 'activity_status', code),
                            round((time.monotonic() - self.started) * 1000), nodes, self.correlation)
        # Root-owned Docker logs: identities and decisions, never queries or keys.
        print(json.dumps({'event': 'memory_access', 'actor': self.principal,
                          'bank': self.bank, 'action': self.action, 'status': code,
                          'request_id': self.correlation,
                          'duration_ms': round((time.monotonic() - self.started) * 1000)}), flush=True)
        data = b'' if code == 202 else json.dumps(value).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Mindspace-Request', self.correlation)
        if code == 405:
            self.send_header('Allow', 'POST')
        self.end_headers()
        self.wfile.write(data)

    def authenticate(self):
        for name, key in self.server.keys.items():
            if hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + key):
                self.principal = name
        if (self.principal == 'obsidian-importer' and
                time.time() >= getattr(self.server, 'importer_expires', 0)):
            self.principal = None
        return self.principal

    def do_GET(self):
        if self.path.startswith('/browser-memory/'):
            from browser_companion.memory_gateway import handle
            handle(self)
            return
        if self.path.startswith('/browser/'):
            from browser_companion.gateway import handle
            handle(self)
            return
        if self.path.startswith('/mcp/'):
            from .mcp_readonly import handle_mcp
            handle_mcp(self)
            return
        if self.path == '/brain' or self.path.startswith('/brain/'):
            from .brain import handle_brain
            handle_brain(self)
            return
        from .bulk_gateway import handle_migration
        handle_migration(self)

    def do_POST(self):
        if self.path.startswith('/browser-memory/'):
            from browser_companion.memory_gateway import handle
            handle(self)
            return
        if self.path.startswith('/browser/'):
            from browser_companion.gateway import handle
            handle(self)
            return
        if self.path.startswith('/mcp/'):
            from .mcp_readonly import handle_mcp
            handle_mcp(self)
            return
        if self.path.startswith('/brain/'):
            from .brain import handle_brain
            handle_brain(self)
            return
        if self.path.startswith('/migration/'):
            from .bulk_gateway import handle_migration
            handle_migration(self)
            return
        parts = self.path.split('/')
        if len(parts) != 4 or parts[1] != 'memory' or parts[2] not in BANKS or parts[3] not in {'retain', 'recall', 'reflect'}:
            self.reply(404, {'error': 'unsupported'}); return
        bank, action = parts[2:]
        self.bank, self.action = bank, action
        principal = self.authenticate()
        if principal is None:
            self.reply(401, {'error': 'unauthorized'}); return
        # Shared bank: agents may read, only administrator may publish reviewed data.
        allowed = {principal, 'shared'} | ({'obsidian'} if principal == 'karen' else set())
        if (principal not in {'admin', 'karen', 'aqua', 'rebecca'} or
                (principal != 'admin' and (bank not in allowed or
                 (bank in {'shared', 'obsidian'} and action != 'recall')))):
            self.reply(403, {'error': 'bank_scope_denied'}); return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 16000 or self.headers.get('Transfer-Encoding'):
                raise ValueError('Invalid size')
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError('Invalid request')
            if action == 'retain':
                item, operation = retain_item(body, bank)
                payload = {'items': [item], 'async': True, 'operation_id': operation}
                endpoint = 'memories'
            else:
                if set(body) != {'query'}:
                    raise ValueError('Only a query is accepted')
                query = checked_text(body['query'], 800)
                payload = {'query': query, 'budget': 'low', 'max_tokens': 512}
                endpoint = 'memories/recall' if action == 'recall' else action
                if action == 'reflect':
                    payload = {'query': query, 'budget': 'low', 'max_tokens': 512,
                               'fact_types': ['world', 'experience'], 'exclude_mental_models': True,
                               'include': {'facts': {}}}
            request = urllib.request.Request('http://hindsight:8888/v1/default/banks/' + bank + '/' + endpoint,
                data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json',
                'Authorization': 'Bearer ' + self.server.upstream_key})
            # Upstream has one global LLM slot across retain and reflect.
            with urllib.request.urlopen(request, timeout=300) as response:
                result = json.loads(response.read(1024 * 1024))
            self.reply(200, result)
        except (ValueError, TypeError, KeyError, RecursionError):
            self.reply(400, {'error': 'invalid_or_sensitive_memory'} )
        except urllib.error.HTTPError as error:
            self.reply(error.code if error.code in {400, 409, 422, 429} else 503, {'error': 'memory_upstream_rejected'})
        except OSError:
            self.reply(503, {'error': 'memory_unavailable'})

    def do_DELETE(self):
        if not self.path.startswith('/migration/'):
            self.reply(404, {'error': 'unsupported'}); return
        from .bulk_gateway import handle_migration
        handle_migration(self)

    def do_OPTIONS(self):
        if self.path.startswith('/browser/'):
            from browser_companion.gateway import handle
            handle(self)
        else:
            self.reply(403, {'error': 'unsupported_preflight'})


def main():
    config = json.loads(Path(os.environ['HINDSIGHT_GATEWAY_KEYS']).read_text())
    required = {'karen', 'aqua', 'rebecca', 'admin'}
    if (not required.issubset(config['clients']) or
            set(config['clients']) - required - {'obsidian-importer', 'obsidian-sync'} or
            any(len(v) < 32 for v in config['clients'].values()) or len(config['upstream']) < 32):
        raise ValueError('Incomplete credentials')
    server = ThreadingHTTPServer(('0.0.0.0', 8080), Handler)
    server.keys, server.upstream_key = config['clients'], config['upstream']
    server.importer_expires = config.get('importer_expires', 0)
    server.browser_memory_hash = config.get('browser_memory_hash', '')
    from .brain import Activity, Backend
    server.activity = Activity()
    server.brain = Backend(server.upstream_key, server.activity)
    server.brain_key = config.get('brain_key', '')
    from .mcp_readonly import validate_clients
    server.mcp_clients = validate_clients(config.get('mcp_clients', {}))
    server.serve_forever()


if __name__ == '__main__':
    main()
