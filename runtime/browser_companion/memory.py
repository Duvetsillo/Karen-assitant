"""Durable daily-document outbox. One async documentary retain at a time, no LLM.

Canonical browser metadata remains the authority for visibility and erasure.
Hindsight receives only a bounded sample per device/UTC day after memory consent.
"""
import json
from pathlib import Path
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import quote
from mindspace.storage import digest


class Transport:
    def __init__(self, key_file):
        self.key = Path(key_file).read_text(encoding='utf-8').strip()
        if len(self.key) < 32:
            raise ValueError('Dedicated memory identity required')

    def request(self, path, body=None):
        request = urllib.request.Request('http://gateway:8080/browser-memory/' + path,
            data=None if body is None else json.dumps(body).encode(),
            headers={'Authorization': 'Bearer ' + self.key, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=15) as response:
            raw = response.read(128 * 1024 + 1)
            if len(raw) > 128 * 1024:
                raise ValueError('Memory receipt exceeded budget')
            return json.loads(raw)


class Mirror:
    def __init__(self, store, authority, transport):
        self.store, self.authority, self.transport = store, authority, transport
        self.stop = threading.Event()
        with store.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS browser_memory (
                    device TEXT NOT NULL, day TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
                    synced_revision INTEGER NOT NULL DEFAULT 0, submitted_revision INTEGER,
                    document_id TEXT, operation_id TEXT, state TEXT NOT NULL DEFAULT 'pending',
                    attempts INTEGER NOT NULL DEFAULT 0,retry_at REAL NOT NULL DEFAULT 0,
                    updated REAL NOT NULL DEFAULT 0, generation INTEGER NOT NULL DEFAULT 1,
                    sample_hash TEXT, PRIMARY KEY(device,day));
                INSERT OR IGNORE INTO browser_memory(device,day) SELECT device,substr(at,1,10) FROM records;
                CREATE TRIGGER IF NOT EXISTS browser_memory_insert AFTER INSERT ON records BEGIN
                    INSERT INTO browser_memory(device,day) VALUES(NEW.device,substr(NEW.at,1,10))
                    ON CONFLICT(device,day) DO UPDATE SET revision=revision+1;
                END;
                CREATE TRIGGER IF NOT EXISTS browser_memory_delete AFTER DELETE ON records BEGIN
                    INSERT INTO browser_memory(device,day) VALUES(OLD.device,substr(OLD.at,1,10))
                    ON CONFLICT(device,day) DO UPDATE SET revision=revision+1;
                END;
                CREATE TRIGGER IF NOT EXISTS browser_memory_correct AFTER UPDATE OF corrected_title,project ON records BEGIN
                    UPDATE browser_memory SET revision=revision+1 WHERE device=NEW.device AND day=substr(NEW.at,1,10);
                END;
                CREATE INDEX IF NOT EXISTS records_device_date ON records(device,at);
            ''')

    def update(self, group, **fields):
        allowed = {'synced_revision', 'submitted_revision', 'document_id', 'operation_id', 'state', 'attempts', 'retry_at', 'generation', 'sample_hash'}
        if not fields or not set(fields) <= allowed:
            raise ValueError('Invalid mirror transition')
        with self.store.connect() as db:
            db.execute('UPDATE browser_memory SET ' + ','.join(key + '=?' for key in fields) + ',updated=? WHERE device=? AND day=?',
                (*fields.values(), time.time(), group['device'], group['day']))

    def present(self, identifier):
        try:
            return self.transport.request('documents/' + quote(identifier, safe='')).get('present') is True
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            error.close(); return False

    def step(self):
        enabled = set(self.authority.request('memory-devices')['devices'])
        stopped = self.authority.request('latch')['stopped']
        with self.store.connect() as db:
            groups = [dict(row) for row in db.execute('SELECT * FROM browser_memory WHERE state!=? AND retry_at<=? ORDER BY updated LIMIT 100', ('blocked', time.time()))]
        for group in groups:
            active = group['device'] in enabled
            if stopped and active:
                continue
            if group['state'] == 'retained' and group['synced_revision'] == group['revision'] and active:
                continue
            if group['state'] == 'not_enabled' and not active and group['synced_revision'] == group['revision']:
                continue
            try:
                if group['state'] == 'submitted':
                    receipt = self.transport.request('operations/' + group['operation_id'])
                    if receipt.get('status') in {'failed', 'cancelled'}:
                        raise ValueError('Document operation failed')
                    if receipt.get('status') != 'completed':
                        return False
                    if not self.present(group['document_id']):
                        raise ValueError('Completed document missing')
                    self.update(group, state='retained', synced_revision=group['submitted_revision'], attempts=0, retry_at=0)
                    return True
                with self.store.connect() as db:
                    candidates = [dict(row) for row in db.execute('''SELECT id,kind,url,
                        COALESCE(corrected_title,title) AS title,query,at,project FROM records
                        WHERE device=? AND at LIKE ? ORDER BY at DESC LIMIT 200''', (group['device'], group['day'] + '%'))]
                sample, seen = [], set()
                for row in candidates:
                    source = (row['url'], row['query'])
                    if source not in seen:
                        seen.add(source); sample.append(row)
                    if len(sample) == 20:
                        break
                if active and sample:
                    sample = self.authority.request('memory-scope', id=group['device'], records=sample)['records']
                sample_hash = digest(sample) if active and sample else None
                if group['document_id'] and active and sample_hash == group['sample_hash']:
                    self.update(group, synced_revision=group['revision'], attempts=0, retry_at=0)
                    return False
                if group['document_id']:
                    self.transport.request('delete', {'document_id': group['document_id']})
                    if self.present(group['document_id']):
                        raise ValueError('Erasure not confirmed')
                    self.update(group, document_id=None, operation_id=None, state='pending', attempts=0, retry_at=0,
                                generation=group['generation'] + 1, sample_hash=None)
                    return True
                if not active or not candidates:
                    self.update(group, state='not_enabled', synced_revision=group['revision'])
                    return False
                receipt = self.transport.request('retain', {'device': group['device'], 'day': group['day'], 'records': sample, 'generation': group['generation']})
                self.update(group, state='submitted', document_id=receipt['document_id'], operation_id=receipt['operation_id'],
                            submitted_revision=group['revision'], sample_hash=sample_hash, attempts=0, retry_at=0)
                return True
            except Exception:
                attempts = group['attempts'] + 1
                self.update(group, attempts=attempts, state='blocked' if attempts >= 3 else group['state'], retry_at=time.time() + min(300, 30 * attempts))
                return False
        return False

    def status(self):
        with self.store.connect() as db:
            rows = db.execute('SELECT state,count(*) FROM browser_memory GROUP BY state').fetchall()
            pending = db.execute('SELECT count(*) FROM browser_memory WHERE revision>synced_revision AND state!=?', ('not_enabled',)).fetchone()[0]
        return {'states': dict(rows), 'pending_groups': pending, 'automatic_generation': False, 'sample_per_day': 20}

    def references(self, devices):
        with self.store.connect() as db:
            rows = [dict(row) for row in db.execute("SELECT device,day,document_id FROM browser_memory WHERE state='retained' AND revision=synced_revision LIMIT 100")]
        return [row for row in rows if row['device'] in devices]

    def run(self):
        while not self.stop.is_set():
            try:
                self.step()
            except Exception:
                pass  # No plaintext history, exception payload, or key in worker logs.
            self.stop.wait(30)
