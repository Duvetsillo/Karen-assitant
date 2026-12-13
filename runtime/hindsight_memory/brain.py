"""Read-only, bounded memory observatory. No inference or invented activity."""
from collections import deque
import hmac
import json
import math
from pathlib import Path
import threading
import time
from urllib.parse import parse_qs, urlsplit
import urllib.error
import urllib.request
import uuid

from .guard import BANKS, checked_text

ASSETS = Path(__file__).with_name('brain_web')
MAX_NODES, MAX_EDGES = 160, 600


class Activity:
    def __init__(self):
        self.lock, self.events, self.sequence = threading.Lock(), deque(maxlen=64), 0
        self.epoch = str(uuid.uuid4())

    def record(self, actor, bank, action, status, milliseconds, nodes=(), request_id=''):
        if bank not in BANKS or action not in {'recall', 'retain', 'reflect', 'read'}:
            return
        with self.lock:
            self.sequence += 1
            self.events.append({'sequence': self.sequence, 'time': time.time(),
                'actor': actor, 'bank': bank, 'action': action, 'status': status,
                'milliseconds': milliseconds, 'nodes': list(nodes)[:8], 'request_id': request_id})

    def snapshot(self, after):
        if type(after) is not int or not 0 <= after <= 2**63 - 1:
            raise ValueError('Invalid event cursor')
        with self.lock:
            return {'epoch': self.epoch, 'sequence': self.sequence,
                    'events': [dict(e) for e in self.events if e['sequence'] > after][-24:]}


def graph_view(raw):
    nodes, identifiers = [], set()
    for row in raw.get('nodes', [])[:MAX_NODES]:
        data = row.get('data', {})
        identifier = data.get('id')
        if not isinstance(identifier, str) or len(identifier) > 128 or identifier in identifiers:
            continue
        identifiers.add(identifier)
        nodes.append({'id': identifier, 'label': str(data.get('label') or data.get('text') or 'Recuerdo')[:96],
                      'date': str(data.get('date', ''))[:40]})
    edges, seen = [], set()
    for row in raw.get('edges', []):
        data = row.get('data', {})
        source, target, kind = data.get('source'), data.get('target'), str(data.get('linkType', 'unknown'))[:30]
        key = (source, target, kind)
        if source not in identifiers or target not in identifiers or source == target or key in seen:
            continue
        seen.add(key)
        weight = data.get('weight', 0)
        weight = float(weight) if isinstance(weight, (int, float)) and math.isfinite(weight) else 0
        edges.append({'source': source, 'target': target, 'kind': kind, 'weight': min(1, max(0, weight))})
        if len(edges) == MAX_EDGES:
            break
    return {'nodes': nodes, 'edges': edges, 'limit': MAX_NODES}


class Backend:
    def __init__(self, key, activity, fetch=None):
        self.key, self.activity = key, activity
        self.cache, self.cache_lock = {}, threading.Lock()
        self.fetch = fetch or self.request

    def request(self, bank, path, body=None):
        if bank not in BANKS:
            raise ValueError('Unregistered bank')
        request = urllib.request.Request('http://hindsight:8888/v1/default/banks/' + bank + '/' + path,
            data=None if body is None else json.dumps(body).encode(),
            headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + self.key})
        with urllib.request.urlopen(request, timeout=12) as response:
            raw = response.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024:
                raise ValueError('Bounded memory response exceeded')
            return json.loads(raw)

    def overview(self, bank):
        if bank not in BANKS:
            raise ValueError('Unregistered bank')
        with self.cache_lock:
            cached = self.cache.get(bank)
            if cached and time.monotonic() - cached[0] < 30:
                return cached[1]
            stats = self.fetch(bank, 'stats')
            graph = graph_view(self.fetch(bank, 'graph?limit=' + str(MAX_NODES)))
            fields = ['total_nodes', 'total_links', 'total_documents', 'pending_operations', 'failed_operations']
            summary = {k: v for k in fields if type(v := stats.get(k)) is int and v >= 0}
            value = {**graph, 'bank': bank, 'stats': summary, 'fetched_at': time.time(),
                     'last_write': stats.get('last_memory_write_at'), 'source': 'Hindsight', 'online': True}
            self.cache[bank] = (time.monotonic(), value)
            return value

    def status(self, bank):
        if bank not in BANKS:
            raise ValueError('Unregistered bank')
        stats = self.fetch(bank, 'stats')
        fields = ['total_nodes', 'total_links', 'total_documents', 'pending_operations', 'failed_operations']
        return {'bank': bank, 'stats': {k: v for k in fields if type(v := stats.get(k)) is int and v >= 0},
                'fetched_at': time.time(), 'last_write': stats.get('last_memory_write_at'), 'online': True}

    def search(self, bank, query):
        if bank not in BANKS:
            raise ValueError('Unregistered bank')
        checked_text(query, 800)
        # Recall query analysis can use an LLM when temporal retrieval is enabled.
        # Never silently change policies or add that workload for this visual tool.
        config = self.fetch(bank, 'config')['config']
        if config.get('enable_temporal_retrieval', True):
            raise ValueError('Source requires a non-generative recall configuration')
        result = self.fetch(bank, 'memories/recall', {'query': query, 'budget': 'low', 'max_tokens': 512})
        items = []
        for row in result.get('results', [])[:8]:
            metadata = row.get('metadata') or {}
            items.append({'id': str(row['id']), 'text': str(row.get('text', ''))[:2400],
                          'path': str(metadata.get('path') or metadata.get('source') or '')[:800],
                          'date': str(metadata.get('source_timestamp') or row.get('mentioned_at') or '')[:40],
                          'verified': metadata.get('verification') == 'verified'})
        return {'bank': bank, 'results': items, 'source': 'Hindsight'}

    def memory(self, bank, identifier):
        identifier = str(uuid.UUID(identifier))
        if bank not in BANKS:
            raise ValueError('Unregistered bank')
        result = self.fetch(bank, 'memories/' + identifier)
        # GET may wrap the unit in a memory key in future providers; do not guess data.
        if not isinstance(result, dict) or not isinstance(result.get('text'), str):
            raise ValueError('Unsupported source detail shape')
        metadata = result.get('metadata') or {}
        return {'id': identifier, 'bank': bank, 'text': result['text'][:4000],
                'path': str(metadata.get('path') or metadata.get('source') or '')[:800],
                'date': str(metadata.get('source_timestamp') or result.get('mentioned_at') or '')[:40],
                'verified': metadata.get('verification') == 'verified'}


def handle_brain(handler):
    path = urlsplit(handler.path)
    assets = {'/brain': ('index.html', 'text/html; charset=utf-8'),
              '/brain/': ('index.html', 'text/html; charset=utf-8'),
              '/brain/brain.css': ('brain.css', 'text/css; charset=utf-8'),
              '/brain/brain.mjs': ('brain.mjs', 'text/javascript; charset=utf-8')}
    assets['/brain/brain-layout.mjs'] = ('brain-layout.mjs', 'text/javascript; charset=utf-8')
    if handler.command == 'GET' and path.path in assets:
        name, mime = assets[path.path]
        data = (ASSETS / name).read_bytes()
        handler.send_response(200)
        handler.send_header('Content-Type', mime)
        handler.send_header('Content-Length', str(len(data)))
        handler.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        handler.send_header('Referrer-Policy', 'no-referrer')
        handler.send_header('X-Content-Type-Options', 'nosniff')
        handler.send_header('Cache-Control', 'no-store')
        handler.end_headers(); handler.wfile.write(data)
        return
    key = getattr(handler.server, 'brain_key', '')
    if not key or not hmac.compare_digest(handler.headers.get('Authorization', ''), 'Bearer ' + key):
        handler.reply(401, {'error': 'unauthorized'}); return
    if handler.headers.get('Origin') not in {None, 'https://192.168.100.115:19443'}:
        handler.reply(403, {'error': 'origin_denied'}); return
    handler.principal, handler.action = 'dashboard', 'brain'
    backend = handler.server.brain
    try:
        params = parse_qs(path.query, max_num_fields=3, strict_parsing=True)
        if any(len(v) != 1 for v in params.values()):
            raise ValueError('Ambiguous arguments')
        bank = params.get('bank', ['obsidian'])[0]
        if bank not in BANKS:
            raise ValueError('Unregistered bank')
        handler.bank = bank
        if handler.command == 'GET' and path.path == '/brain/api/overview' and set(params) <= {'bank'}:
            result = backend.overview(bank)
        elif handler.command == 'GET' and path.path == '/brain/api/status' and set(params) <= {'bank'}:
            result = backend.status(bank)
        elif handler.command == 'GET' and path.path == '/brain/api/events' and set(params) <= {'after'}:
            result = backend.activity.snapshot(int(params.get('after', ['0'])[0]))
        elif handler.command == 'GET' and path.path == '/brain/api/memory' and set(params) == {'bank', 'id'}:
            result = backend.memory(bank, params['id'][0]); handler.action = 'read'
        elif handler.command == 'POST' and path.path == '/brain/api/search' and not params:
            size = int(handler.headers.get('Content-Length', '0'))
            if not 0 < size <= 4096 or handler.headers.get('Transfer-Encoding'):
                raise ValueError('Invalid search size')
            body = json.loads(handler.rfile.read(size))
            if not isinstance(body, dict) or set(body) != {'bank', 'query'}:
                raise ValueError('Invalid search')
            if not isinstance(body['bank'], str) or body['bank'] not in BANKS:
                raise ValueError('Unregistered bank')
            handler.bank, handler.action = body['bank'], 'recall'
            result = backend.search(body['bank'], body['query'])
        else:
            handler.reply(404, {'error': 'unsupported'}); return
        handler.reply(200, result)
    except (ValueError, TypeError, KeyError, RecursionError):
        handler.reply(400, {'error': 'invalid_or_unsupported_read'})
    except (OSError, urllib.error.HTTPError):
        handler.reply(503, {'error': 'memory_source_unavailable'})
