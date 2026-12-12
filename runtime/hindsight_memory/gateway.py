"""Authenticated per-bank boundary. The upstream operator key never reaches agents."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
import os
from pathlib import Path
import urllib.error
import urllib.request

from .guard import BANKS, checked_text, retain_item


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, value):
        data = json.dumps(value).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        parts = self.path.split('/')
        if len(parts) != 4 or parts[1] != 'memory' or parts[2] not in BANKS or parts[3] not in {'retain', 'recall', 'reflect'}:
            self.reply(404, {'error': 'unsupported'}); return
        bank, action = parts[2:]
        principal = None
        for name, key in self.server.keys.items():
            if hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + key):
                principal = name
        if principal is None:
            self.reply(401, {'error': 'unauthorized'}); return
        # Shared bank: agents may read, only administrator may publish reviewed data.
        if principal != 'admin' and (bank not in {principal, 'shared'} or (bank == 'shared' and action == 'retain')):
            self.reply(403, {'error': 'bank_scope_denied'}); return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 16000 or self.headers.get('Transfer-Encoding'):
                raise ValueError('Invalid size')
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError('Invalid request')
            if action == 'retain':
                item, operation = retain_item(body)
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


def main():
    config = json.loads(Path(os.environ['HINDSIGHT_GATEWAY_KEYS']).read_text())
    if (set(config['clients']) != {'karen', 'aqua', 'rebecca', 'admin'} or
            any(len(v) < 32 for v in config['clients'].values()) or len(config['upstream']) < 32):
        raise ValueError('Incomplete credentials')
    server = ThreadingHTTPServer(('0.0.0.0', 8080), Handler)
    server.keys, server.upstream_key = config['clients'], config['upstream']
    server.serve_forever()


if __name__ == '__main__':
    main()
