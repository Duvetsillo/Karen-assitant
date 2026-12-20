"""Operator device inventory. Local observation does not contact the network."""
import json
import platform
import time
from uuid import NAMESPACE_DNS, uuid5

from .projects import bounded_text
from .storage import Database, canonical, identifier

METHODS = {'local', 'home-assistant', 'proxmox', 'unifi', 'nas', 'alexa', 'fire-tv', 'apple', 'bluetooth'}
CAPABILITIES = {'inventory', 'availability', 'metrics', 'presence'}


class Devices(Database):
    def __init__(self, path):
        super().__init__(path)
        with self.connect() as db:
            db.execute('''
                CREATE TABLE IF NOT EXISTS ambient_devices(
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, method TEXT NOT NULL,
                    location TEXT NOT NULL, capabilities TEXT NOT NULL, permission TEXT NOT NULL,
                    last_seen REAL
                )
            ''')

    def list(self):
        now = time.time()
        with self.connect() as db:
            rows = db.execute('SELECT * FROM ambient_devices ORDER BY last_seen DESC, name LIMIT 200').fetchall()
        return [{**dict(row), 'capabilities': json.loads(row['capabilities']),
                 'availability': ('observed' if now - row['last_seen'] <= 300 else 'stale')
                 if row['last_seen'] is not None else 'unverified'} for row in rows]

    def register(self, device):
        if set(device) != {'id', 'name', 'method', 'location', 'capabilities'}:
            raise ValueError('Invalid device declaration')
        identifier(device['id'])
        bounded_text(device['name'], 80)
        bounded_text(device['location'], 80)
        capabilities = device['capabilities']
        if (device['method'] not in METHODS - {'local'} or not isinstance(capabilities, list) or
                not 1 <= len(capabilities) <= len(CAPABILITIES) or len(set(capabilities)) != len(capabilities) or
                not set(capabilities) <= CAPABILITIES):
            raise ValueError('Invalid device declaration')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT count(*) FROM ambient_devices').fetchone()[0] >= 199:
                raise TimeoutError('Device inventory full')
            db.execute('INSERT INTO ambient_devices VALUES (?,?,?,?,?,\'requires_approval\',NULL)',
                       (device['id'], device['name'], device['method'], device['location'], canonical(capabilities)))

    def observe_local(self):
        system, host = platform.system(), platform.node()
        device = str(uuid5(NAMESPACE_DNS, 'karen:local:' + host + ':' + system))
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT count(*) FROM ambient_devices').fetchone()[0] >= 200 and not db.execute(
                'SELECT 1 FROM ambient_devices WHERE id=? AND method=\'local\'', (device,)
            ).fetchone():
                raise TimeoutError('Device inventory full')
            db.execute('''
                INSERT INTO ambient_devices VALUES (?,?,?,?,?,'read_local',?)
                ON CONFLICT(id) DO UPDATE SET last_seen=excluded.last_seen
                WHERE ambient_devices.method='local'
            ''', (device, system + ' · equipo actual', 'local', 'Nodo de Core',
                  canonical(['inventory', 'availability']), time.time()))
        return device
