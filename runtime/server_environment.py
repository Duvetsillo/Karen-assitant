"""Read-only infrastructure adapters and a bounded local Home Assistant index.

Credentials come from environment/systemd, never from retrieved documents.
All remote names, states and attributes are untrusted reported data.
"""
from concurrent.futures import ThreadPoolExecutor
import asyncio
import hashlib
import json
import os
import re
import sqlite3
import time
from urllib.parse import urlsplit, quote

import requests

from server_inference import normalize


def endpoint(url):
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' and not (parsed.scheme == 'http' and
            parsed.hostname in {'localhost', '127.0.0.1', '::1'})):
        raise ValueError('Remote services require TLS or an authenticated loopback tunnel')
    if (not parsed.hostname or parsed.username or parsed.password or parsed.query or
            parsed.fragment or parsed.path not in {'', '/'}):
        raise ValueError('Invalid service endpoint')
    return url.rstrip('/')


class ReadAPI:
    def __init__(self, url, authorization, ca=True, session=None):
        self.url = endpoint(url)
        if ca is not True and (not isinstance(ca, str) or not ca):
            raise ValueError('TLS validation cannot be disabled')
        if not authorization or '\n' in authorization or '\r' in authorization:
            raise ValueError('Invalid credential')
        self.ca = ca
        self.session = session or requests.Session()
        self.session.trust_env = False
        self.authorization = authorization

    def get(self, path):
        started = time.monotonic()
        response = self.session.get(self.url + path,
            headers={'Authorization': self.authorization}, timeout=(3, 5),
            verify=self.ca, allow_redirects=False, stream=True)
        try:
            if response.status_code != 200:
                raise RuntimeError('Source unavailable')
            chunks, size = [], 0
            for chunk in response.iter_content(65536):
                size += len(chunk)
                if size > 8 * 1024 * 1024 or time.monotonic() - started > 10:
                    raise ValueError('Source response exceeds budget')
                chunks.append(chunk)
            return json.loads(b''.join(chunks))
        finally:
            response.close()


class Proxmox(ReadAPI):
    def snapshot(self, identity):
        if not re.fullmatch(r'[a-z0-9_-]{1,64}', identity):
            raise ValueError('Invalid node identity')
        started = time.time()
        try:
            nodes = self.get('/api2/json/nodes')['data']
            resources = self.get('/api2/json/cluster/resources')['data']
            statuses = []
            for node in nodes[:16]:
                name = node['node']
                if not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', name):
                    raise ValueError('Invalid reported node name')
                status = self.get('/api2/json/nodes/' + quote(name, safe='') + '/status')['data']
                statuses.append({'node': name, **{k: status.get(k) for k in
                    ('cpu', 'memory', 'rootfs', 'uptime', 'loadavg', 'swap')}})
            # Numeric fields and names are evidence; absent sensors are unknown.
            fields = ('id', 'type', 'node', 'vmid', 'name', 'status', 'cpu', 'maxcpu',
                      'mem', 'maxmem', 'disk', 'maxdisk', 'uptime', 'netin', 'netout')
            return {'id': identity, 'observed_at': started, 'available': True, 'untrusted': True,
                    'nodes': statuses, 'resources': [{k: r.get(k) for k in fields} for r in resources[:1000]],
                    'temperatures': None, 'smart': None, 'backups': None}
        except (requests.RequestException, RuntimeError, ValueError, KeyError, TypeError):
            return {'id': identity, 'observed_at': started, 'available': False,
                    'error': 'source_unavailable'}


def infrastructure(config):
    """Independent nodes are queried concurrently; no clustering or mutation API."""
    if not isinstance(config, dict) or len(config) > 8:
        raise ValueError('At most eight nodes')
    def collect(item):
        identity, node = item
        try:
            token = os.environ.get(node['token_env'])
            if not token:
                return {'id': identity, 'available': False, 'error': 'credential_missing'}
            return Proxmox(node['url'], 'PVEAPIToken=' + token, node.get('ca', True)).snapshot(identity)
        except (KeyError, TypeError, ValueError, OSError):
            return {'id': identity, 'available': False, 'error': 'configuration_invalid'}
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(collect, config.items()))


class EnvironmentStore:
    """Additive tables in the supplied existing SQLite, never a private-memory dump."""

    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=5)
        self.db.execute('PRAGMA busy_timeout=5000')
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS karen_ha_entities(
                entity_id TEXT PRIMARY KEY, body TEXT NOT NULL, updated REAL NOT NULL);
            CREATE VIRTUAL TABLE IF NOT EXISTS karen_ha_search USING fts5(entity_id UNINDEXED, terms);
            CREATE TABLE IF NOT EXISTS karen_environment_events(
                sequence INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,
                identity TEXT NOT NULL, observed REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS karen_environment_alerts(
                identity TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, last_emitted REAL NOT NULL);
        ''')

    def close(self):
        self.db.close()

    def snapshot(self, states, entities=(), devices=(), areas=()):
        registry = {r['entity_id']: r for r in entities}
        device_index = {r['id']: r for r in devices}
        area_index = {r['area_id']: r for r in areas}
        rows = []
        for state in states:
            identity = state['entity_id']
            if not re.fullmatch(r'[a-z_]+\.[a-z0-9_]+', identity):
                raise ValueError('Invalid entity')
            record = registry.get(identity, {})
            device = device_index.get(record.get('device_id'), {})
            area = area_index.get(record.get('area_id') or device.get('area_id'), {})
            attributes = state.get('attributes', {})
            body = {'entity_id': identity, 'name': record.get('name') or attributes.get('friendly_name') or identity,
                    'aliases': record.get('aliases', []), 'device_id': record.get('device_id'),
                    'area': area.get('name'), 'state': state.get('state'),
                    'unit': attributes.get('unit_of_measurement'), 'untrusted': True}
            rows.append(body)
        with self.db:
            self.db.execute('DELETE FROM karen_ha_entities')
            self.db.execute('DELETE FROM karen_ha_search')
            for row in rows:
                self._put(row)

    def _put(self, row):
        identity = row['entity_id']
        self.db.execute('INSERT OR REPLACE INTO karen_ha_entities VALUES(?,?,?)',
                        (identity, json.dumps(row), time.time()))
        self.db.execute('DELETE FROM karen_ha_search WHERE entity_id=?', (identity,))
        terms = normalize(' '.join([identity, row['name'], row.get('area') or '', *row.get('aliases', [])]))
        self.db.execute('INSERT INTO karen_ha_search VALUES(?,?)', (identity, terms))

    def state_changed(self, event):
        data = event.get('data', {})
        identity, state = data.get('entity_id'), data.get('new_state')
        old = self.db.execute('SELECT body FROM karen_ha_entities WHERE entity_id=?', (identity,)).fetchone()
        with self.db:
            if state is None:
                self.db.execute('DELETE FROM karen_ha_entities WHERE entity_id=?', (identity,))
                self.db.execute('DELETE FROM karen_ha_search WHERE entity_id=?', (identity,))
            elif old:
                row = json.loads(old[0])
                row['state'] = state.get('state')
                self._put(row)
            else:
                # Unknown entity needs a registry refresh to resolve room/aliases.
                return False
            self.db.execute('INSERT INTO karen_environment_events(kind,identity,observed) VALUES(?,?,?)',
                            ('ha.state_changed', identity, time.time()))
            self.db.execute('DELETE FROM karen_environment_events WHERE sequence < '
                            '(SELECT COALESCE(MAX(sequence),0)-1000 FROM karen_environment_events)')
        return True

    def events(self, after=0, limit=50):
        if type(after) is not int or after < 0 or type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('Invalid event cursor')
        return [{'sequence': row[0], 'kind': row[1], 'identity': row[2], 'observed_at': row[3]}
                for row in self.db.execute('SELECT sequence,kind,identity,observed FROM '
                    'karen_environment_events WHERE sequence>? ORDER BY sequence LIMIT ?', (after, limit))]

    def search(self, query, limit=5, max_age=120):
        tokens = re.findall(r'[a-z0-9_]+', normalize(query))[:12]
        if not tokens:
            return []
        expression = ' AND '.join('"' + token + '"*' for token in tokens)
        rows = self.db.execute('''SELECT e.body,e.updated FROM karen_ha_search s
            JOIN karen_ha_entities e ON e.entity_id=s.entity_id
            WHERE karen_ha_search MATCH ? ORDER BY rank LIMIT ?''',
                              (expression, max(1, min(20, limit))))
        return [{**json.loads(body), 'stale': time.time() - updated > max_age} for body, updated in rows]

    def alert(self, identity, severity, facts, cooldown=3600, now=None):
        if severity not in {'warning', 'critical'}:
            return False
        now = time.time() if now is None else now
        digest = hashlib.sha256(json.dumps([severity, facts], sort_keys=True).encode()).hexdigest()
        with self.db:
            previous = self.db.execute('SELECT fingerprint,last_emitted FROM karen_environment_alerts '
                                       'WHERE identity=?', (identity,)).fetchone()
            if previous and (previous[0] == digest or now - previous[1] < cooldown):
                return False
            self.db.execute('INSERT OR REPLACE INTO karen_environment_alerts VALUES(?,?,?)',
                            (identity, digest, now))
        return True  # A local recommendation; caller has no notification permission.


class HomeAssistant(ReadAPI):
    def states(self):
        return self.get('/api/states')

    def prepare_action(self, candidates, service, allowed):
        """Fail closed. Returns a proposal, never an authorization or HTTP write."""
        if len(candidates) != 1 or candidates[0].get('stale', True):
            raise ValueError('Resolve one fresh entity before requesting approval')
        identity = candidates[0]['entity_id']
        domain = identity.split('.')[0]
        if domain not in {'light', 'switch'} or service not in {'turn_on', 'turn_off'}:
            raise PermissionError('Sensitive action requires the existing approval workflow')
        if service not in allowed.get(identity, []):
            raise PermissionError('Entity/service not authorized')
        return {'entity_id': identity, 'domain': domain, 'service': service,
                'requires_approval': True, 'executed': False}


async def mirror_home(config, token, store, stop, transport=None):
    """Reuse the existing HA WebSocket transport; snapshot after each disconnect.

    Periodic snapshots refresh registries and expire stale records. The existing
    transport does not replay events; a reconnect window is repaired by snapshot.
    No service call, camera stream or notification is performed.
    """
    if transport is None:
        from karen_core2.home import HomeAssistant as HomeTransport
        transport = HomeTransport({'url': endpoint(config['url']), 'token': token,
                                   'allowed': {}, 'timeout': 10})
    failures = 0
    while not stop.is_set():
        watch = None
        try:
            registries, states = await asyncio.gather(transport.registries(), asyncio.to_thread(transport.states))
            store.snapshot(states, **registries)
            selected = {row['entity_id'] for row in states}
            if not selected:
                await asyncio.sleep(1)
                continue
            def changed(event):
                store.state_changed({'data': {'entity_id': event['entity_id'],
                    'new_state': {'state': event['state']} if event['state'] is not None else None}})
            watch = asyncio.create_task(transport.watch(stop, changed, entities=selected, attempts=1))
            # End the session after 60 s so new/renamed/removed entities are synced.
            # This bounds index staleness even when registry events are unavailable.
            deadline = time.monotonic() + 60
            while not stop.is_set() and not watch.done() and time.monotonic() < deadline:
                await asyncio.sleep(.25)
            failures = 0 if transport.events_connected else min(failures + 1, 5)
        except (ConnectionError, ValueError, requests.RequestException):
            failures = min(failures + 1, 5)
        finally:
            if watch and not watch.done():
                watch.cancel()
                try:
                    await watch
                except asyncio.CancelledError:
                    pass
        for _ in range(4 * min(2**failures, 30)):
            if stop.is_set():
                return
            await asyncio.sleep(.25)
