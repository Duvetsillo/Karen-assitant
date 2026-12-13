"""Independent Browser Guardian. Root-owned policy, own audit and consent database.

The HTTP data service cannot edit this policy, audit, consent or emergency latch.
Reuses Mindspace Guardian and the existing peer-credential Unix protocol.
"""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import socket
import socketserver
import sqlite3
import threading
import time
import uuid

from mindspace.guardian import Guardian
from mindspace.note_guardian import Handler as PeerHandler
from mindspace.storage import Database
from .privacy import clean_record
from .server import validate_config
from .rpc import Client


def fingerprint(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Authority:
    def __init__(self, policy, state, latch, allowed_uid):
        self.policy_path, self.state, self.allowed_uid = Path(policy), Path(state), allowed_uid
        self.guardian = Guardian(self.state / 'audit.sqlite', Path(latch))
        self.lock, self.rates = threading.RLock(), {}
        self.consent_db = Database(self.state / 'consent.sqlite')
        with self.consent_db.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS consent(id TEXT PRIMARY KEY,active INTEGER NOT NULL,revoked INTEGER NOT NULL,at REAL NOT NULL)')
            fields = {row[1] for row in db.execute('PRAGMA table_info(consent)')}
            for name, definition in [('source_since', 'REAL'), ('history_window', "TEXT DEFAULT 'none'"), ('memory_enabled', 'INTEGER DEFAULT 0'), ('grant_hash', 'TEXT')]:
                if name not in fields:
                    db.execute('ALTER TABLE consent ADD COLUMN ' + name + ' ' + definition)

    def policy(self):
        policy = json.loads(self.policy_path.read_text(encoding='utf-8'))
        validate_config({key: policy[key] for key in ('devices', 'projects', 'retention_days')})
        if policy.get('origin') != 'https://192.168.100.115:19443':
            raise ValueError('Unregistered public origin')
        if len(policy['operator_hash']) != 64 or not isinstance(policy['readers'], dict):
            raise ValueError('Incomplete independent authority')
        return policy

    def state_of(self, identifier):
        with self.consent_db.connect() as db:
            row = db.execute('SELECT active,revoked,source_since,history_window,memory_enabled,grant_hash FROM consent WHERE id=?', (identifier,)).fetchone()
        valid = bool(row and row[5] == self.grant_hash(identifier))
        return {'consent': bool(row and row[0] and valid), 'revoked': bool(row and row[1]),
                'history_since': row[2] if row else None, 'history_window': row[3] if row else 'none',
                'memory_enabled': bool(row and row[4])}

    def grant_hash(self, identifier):
        policy = self.policy()
        return fingerprint(json.dumps({'grant': policy['devices'].get(identifier),
            'retention_days': policy['retention_days']}, sort_keys=True, separators=(',', ':')))

    def change(self, identifier, active, revoked):
        with self.consent_db.connect() as db:
            db.execute('INSERT INTO consent(id,active,revoked,at) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET active=excluded.active,revoked=excluded.revoked,at=excluded.at',
                       (identifier, active, revoked, time.time()))

    def handle(self, peer_uid, request):
        try:
            return self._handle(peer_uid, request)
        except Exception:
            self.guardian.audit.write('', '', 'browser.authority', 'denied')
            raise

    def blocked(self):
        return self.guardian.blocked() or (self.state / 'STOP').exists()

    def _handle(self, peer_uid, request):
        memory_peer = peer_uid == 1000 and isinstance(request, dict) and request.get('operation') == 'memory-scope'
        if (peer_uid != self.allowed_uid and not memory_peer) or not isinstance(request, dict):
            raise PermissionError('Untrusted process')
        if set(request) - {'operation', 'credential', 'origin', 'path', 'records', 'id', 'history_window', 'memory'}:
            raise ValueError('Unknown security fields')
        policy = self.policy()
        operation = request.get('operation')
        if operation == 'memory-devices':
            return {'devices': [identifier for identifier in policy['devices'] if
                time.time() < policy['devices'][identifier]['expires'] and
                self.state_of(identifier)['consent'] and not self.state_of(identifier)['revoked'] and self.state_of(identifier)['memory_enabled']]}
        if operation == 'memory-scope':
            identifier = str(uuid.UUID(request['id']))
            state = self.state_of(identifier)
            if self.blocked() or not state['consent'] or state['revoked'] or not state['memory_enabled']:
                raise PermissionError('Memory consent missing or stopped')
            grant = policy['devices'][identifier]
            if time.time() >= grant['expires']:
                raise PermissionError('Memory authorization expired')
            records = request.get('records')
            if not isinstance(records, list) or not 1 <= len(records) <= 20:
                raise ValueError('Bounded source sample required')
            normalized = [clean_record(row, grant['domains'], source_since=0) for row in records]
            if any(row['kind'] not in grant['scopes'] for row in normalized):
                raise PermissionError('Source not granted')
            self.guardian.audit.write('', identifier, 'browser.memory.document', 'permitted')
            return {'records': normalized}
        if operation == 'latch':
            return {'stopped': self.blocked()}
        if operation == 'origin':
            return {'allowed': request.get('origin') in {g['origin'] for g in policy['devices'].values()}}
        supplied = request.get('credential', '')
        if not isinstance(supplied, str) or len(supplied) > 200:
            raise ValueError('Invalid credential')
        hashed = fingerprint(supplied)
        if operation in {'operator', 'stop', 'admin-revoke'}:
            if (request.get('origin') not in {None, policy['origin']} or
                    not hmac.compare_digest(hashed, policy['operator_hash'])):
                raise PermissionError('Operator required')
            if operation == 'stop':
                # Independent sticky latch; no API can clear it. External root latch also remains available.
                (self.state / 'STOP').touch(exist_ok=True)
            if operation == 'admin-revoke':
                identifier = str(uuid.UUID(request['id']))
                self.change(identifier, False, True)
            self.guardian.audit.write('', '', 'browser.' + operation, 'permitted')
            return {'permitted': True}
        if operation == 'reader':
            if self.blocked():
                raise PermissionError('Stopped')
            for identity, reader in policy['readers'].items():
                if identity == 'karen' and time.time() < reader['expires'] and hmac.compare_digest(hashed, reader['key_hash']):
                    self.guardian.audit.write('', 'karen', 'browser.context.read', 'permitted')
                    return {'identity': 'karen', 'devices': [identifier for identifier in policy['devices']
                        if time.time() < policy['devices'][identifier]['expires'] and
                        self.state_of(identifier)['consent'] and not self.state_of(identifier)['revoked']]}
            raise PermissionError('No browser history scope')
        if operation not in {'inspect', 'consent', 'authorize', 'revoke', 'validate'}:
            raise PermissionError('Unknown operation')
        with self.lock:
            for identifier, grant in policy['devices'].items():
                if not hmac.compare_digest(hashed, grant['key_hash']):
                    continue
                state = self.state_of(identifier)
                if request.get('origin') != grant['origin'] or time.time() >= grant['expires'] or state['revoked']:
                    raise PermissionError('Expired, revoked or origin mismatch')
                if operation == 'revoke':
                    self.change(identifier, False, True)
                elif self.blocked():
                    raise PermissionError('Stopped')
                elif operation == 'consent':
                    history_window = request.get('history_window', 'none')
                    memory = request.get('memory', False)
                    if history_window not in {'none', '7', '30', '90', 'all'} or type(memory) is not bool:
                        raise ValueError('Explicit bounded consent required')
                    if history_window != 'none' and 'history' not in grant['scopes']:
                        raise PermissionError('History source not granted')
                    self.guardian.audit.write('', identifier, 'browser.consent', 'permitted')
                    since = 0 if history_window == 'all' else time.time() - int(history_window) * 86400 if history_window != 'none' else time.time()
                    current = self.state_of(identifier)
                    if current['consent'] and current['history_window'] == history_window:
                        since = current['history_since']  # Resume the exact previously authorized historical floor.
                    with self.consent_db.connect() as db:
                        db.execute('''INSERT INTO consent(id,active,revoked,at,source_since,history_window,memory_enabled,grant_hash)
                            VALUES(?,1,0,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET active=1,revoked=0,at=excluded.at,
                            source_since=excluded.source_since,history_window=excluded.history_window,memory_enabled=excluded.memory_enabled,
                            grant_hash=excluded.grant_hash''',
                                   (identifier, time.time(), since, history_window, memory, self.grant_hash(identifier)))
                elif operation in {'authorize', 'validate'} and not state['consent']:
                    raise PermissionError('Explicit consent missing')
                result = {'id': identifier, 'grant': grant, **self.state_of(identifier)}
                if operation == 'validate':
                    records = request.get('records')
                    if not isinstance(records, list) or not 1 <= len(records) <= 25:
                        raise ValueError('Bounded batch required')
                    now = time.monotonic()
                    recent = [at for at in self.rates.get(identifier, []) if at > now - 60]
                    if len(recent) >= 6:
                        raise PermissionError('Rate limited')
                    current = self.state_of(identifier)
                    normalized = [clean_record(row, grant['domains'], source_since=current['history_since'] if isinstance(row, dict) and row.get('kind') == 'history' else None) for row in records]
                    if any(row['kind'] not in grant['scopes'] for row in normalized):
                        raise PermissionError('Source outside consent')
                    self.rates[identifier] = [*recent, now]
                    result['records'] = normalized
                result['grant'] = {**grant, 'history_since': self.state_of(identifier)['history_since']}
                self.guardian.audit.write('', identifier, 'browser.' + operation, 'permitted')
                return result
        raise PermissionError('Unknown device')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', type=Path, required=True)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--socket', type=Path, required=True)
    parser.add_argument('--latch', type=Path, required=True)
    parser.add_argument('--peer-uid', type=int, default=1111)
    args = parser.parse_args()
    import fcntl
    lock = (args.state / 'guardian.lock').open('a')
    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    authority = Authority(args.policy, args.state, args.latch, args.peer_uid)
    authority.policy()
    # Only the guardian identity owns this private runtime directory.
    if args.socket.exists():
        if not args.socket.is_socket():
            raise ValueError('Unexpected runtime file')
        args.socket.unlink()
    with socketserver.UnixStreamServer(str(args.socket), PeerHandler) as server:
        server.guardian = authority
        os.chmod(args.socket, 0o660)
        server.serve_forever(poll_interval=0.5)


if __name__ == '__main__':
    main()
