"""Operator device inventory. Local observation does not contact the network."""
import json
from ipaddress import ip_address
import platform
import re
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
            db.execute('''
                CREATE TABLE IF NOT EXISTS ambient_proxmox(
                    device TEXT PRIMARY KEY REFERENCES ambient_devices(id),
                    addresses TEXT NOT NULL, status TEXT NOT NULL, verified_at REAL NOT NULL)
            ''')

    def list(self):
        now = time.time()
        with self.connect() as db:
            rows = db.execute('''
                SELECT base.*,p.addresses,p.status,p.verified_at FROM ambient_devices base
                LEFT JOIN ambient_proxmox p ON p.device=base.id
                ORDER BY coalesce(p.verified_at,last_seen) DESC, name LIMIT 200
            ''').fetchall()
        items = []
        for row in rows:
            last = row['verified_at'] if row['verified_at'] is not None else row['last_seen']
            availability = 'unverified' if last is None else 'stale' if now - last > 300 else (
                'offline' if row['status'] == 'stopped' else 'observed')
            item = {**dict(row), 'capabilities': json.loads(row['capabilities']), 'availability': availability}
            item['addresses'] = json.loads(row['addresses']) if row['addresses'] else []
            if row['verified_at'] is not None:
                item.update(type='lxc', source='proxmox-ssh', confidence='authenticated_inventory', control=None)
            items.append(item)
        return items

    def observe_proxmox(self, data):
        if set(data) != {'profile', 'guest', 'status', 'addresses'}:
            raise ValueError('Invalid Proxmox observation')
        profile, guest, status, addresses = (data[key] for key in ('profile', 'guest', 'status', 'addresses'))
        if (not isinstance(profile, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,62}', profile) or
                type(guest) is not int or not 1 <= guest <= 999999999 or status not in {'running', 'stopped'} or
                not isinstance(addresses, list) or len(addresses) > 12 or (status == 'stopped' and addresses)):
            raise ValueError('Invalid Proxmox evidence')
        clean = sorted({str(ip_address(value)) for value in addresses if isinstance(value, str)})
        if any(not isinstance(value, str) for value in addresses):
            raise ValueError('Invalid address')
        device = str(uuid5(NAMESPACE_DNS, f'karen:proxmox:{profile.casefold()}:{guest}'))
        now = time.time()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            stored = db.execute('SELECT method,permission FROM ambient_devices WHERE id=?', (device,)).fetchone()
            if stored and (stored['method'], stored['permission']) != ('proxmox', 'read_inventory'):
                raise ValueError('Proxmox observation would overwrite a declared device')
            if not stored and db.execute('SELECT count(*) FROM ambient_devices').fetchone()[0] >= 200:
                raise TimeoutError('Device inventory full')
            db.execute('''
                INSERT INTO ambient_devices VALUES (?,?,?,'Proxmox',?,'read_inventory',?)
                ON CONFLICT(id) DO UPDATE SET last_seen=coalesce(excluded.last_seen,ambient_devices.last_seen)
            ''', (device, f'CT {guest}', 'proxmox', canonical(['inventory', 'availability']),
                  now if status == 'running' else None))
            db.execute('''
                INSERT INTO ambient_proxmox VALUES (?,?,?,?)
                ON CONFLICT(device) DO UPDATE SET addresses=excluded.addresses,
                                                status=excluded.status, verified_at=excluded.verified_at
            ''', (device, canonical(clean), status, now))
        return device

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
