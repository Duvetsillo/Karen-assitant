"""Logical conversation replication. Server authority, UUID dedupe, no SQLite file copying."""
from contextlib import closing, contextmanager
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import stat
import threading
import time

from .registry import FOUNDERS
from .storage import canonical, identifier

FIELDS = ('id', 'agent', 'prompt', 'answer', 'state', 'created', 'updated', 'metrics')
STATES = {'queued', 'running', 'complete', 'failed', 'cancelled', 'interrupted'}


def conversation_page(world, offset=0, limit=25):
    if type(offset) is not int or not 0 <= offset <= 100000 or type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError('Invalid replication page')
    with world.connect() as db:
        rows = [dict(r) for r in db.execute('SELECT ' + ','.join(FIELDS) +
                    ' FROM jobs ORDER BY id LIMIT ? OFFSET ?', (limit + 1, offset))]
    result = {'schema': 1, 'rows': rows[:limit], 'next': offset + limit if len(rows) > limit else None}
    result['etag'] = hashlib.sha256(canonical(result).encode()).hexdigest()
    return result


class Replica:
    def __init__(self, path):
        self.path = Path(path)
        if str(self.path).startswith(('\\\\', '//')):
            raise ValueError('Replica must stay on a local disk')
        for part in (self.path, *self.path.parents):
            try:
                info = part.lstat()
            except FileNotFoundError:
                continue
            if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
                raise ValueError('Replica links are forbidden')
        self.lock = threading.RLock()
        with self.connect() as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if tables and not {'replica_jobs', 'outbox', 'pages'} <= tables:
                raise ValueError('Refusing to modify another application database')
            if db.execute('PRAGMA user_version').fetchone()[0] not in {0, 1}:
                raise ValueError('Unrecognized replica version')
            db.executescript('''
                CREATE TABLE IF NOT EXISTS replica_jobs(
                    id TEXT PRIMARY KEY,agent TEXT,prompt TEXT,answer TEXT,state TEXT,
                    created REAL,updated REAL,metrics TEXT);
                CREATE INDEX IF NOT EXISTS replica_agent ON replica_jobs(agent,created);
                CREATE TABLE IF NOT EXISTS outbox(
                    id TEXT PRIMARY KEY,agent TEXT,text TEXT,created REAL,
                    status TEXT NOT NULL DEFAULT 'queued',attempts INTEGER NOT NULL DEFAULT 0,
                    cancel_requested INTEGER NOT NULL DEFAULT 0,error TEXT);
                CREATE TABLE IF NOT EXISTS pages(offset INTEGER PRIMARY KEY,etag TEXT,next_offset INTEGER);
            ''')
            db.execute('PRAGMA user_version=1')

    def connect(self):
        @contextmanager
        def connection():
            with self.lock, closing(sqlite3.connect(self.path, timeout=3)) as db:
                db.row_factory = sqlite3.Row
                with db:
                    yield db
        return connection()

    def enqueue(self, data):
        if not isinstance(data, dict) or set(data) != {'id', 'agent', 'text'}:
            raise ValueError('Invalid queued message')
        identifier(data['id'])
        if data['agent'] not in FOUNDERS or not isinstance(data['text'], str) or not 0 < len(data['text'].strip()) <= 4000:
            raise ValueError('Invalid queued message')
        with self.connect() as db:
            old = db.execute('SELECT * FROM outbox WHERE id=?', (data['id'],)).fetchone()
            if old and (old['agent'] != data['agent'] or old['text'] != data['text']):
                raise ValueError('Local idempotency conflict')
            existing = db.execute('SELECT * FROM replica_jobs WHERE id=?', (data['id'],)).fetchone()
            if existing and (existing['agent'] != data['agent'] or existing['prompt'] != data['text']):
                raise ValueError('Server idempotency conflict')
            if not old and not existing:
                if db.execute("SELECT count(*) FROM outbox WHERE status='queued'").fetchone()[0] >= 32:
                    raise TimeoutError('Local queue full')
                db.execute('INSERT INTO outbox(id,agent,text,created) VALUES(?,?,?,?)',
                           (data['id'], data['agent'], data['text'], time.time()))
        return existing and dict(existing) or self.queued_job(data['id'])

    def queued_job(self, request_id):
        with self.connect() as db:
            row = dict(db.execute('SELECT * FROM outbox WHERE id=?', (request_id,)).fetchone())
        return {'id': row['id'], 'agent': row['agent'], 'prompt': row['text'], 'answer': '',
                'created': row['created'], 'updated': row['created'],
                'state': 'failed' if row['status'] == 'conflict' else 'cancelled' if row['status'] == 'cancelled' else 'queued',
                'metrics': json.dumps({'replica': True, 'pending_sync': row['status'] == 'queued',
                                       'cancel_requested': bool(row['cancel_requested'])})}

    @staticmethod
    def validate(row):
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            raise ValueError('Unrecognized replicated record')
        identifier(row['id'])
        if row['agent'] not in FOUNDERS or row['state'] not in STATES:
            raise ValueError('Invalid replicated identity/state')
        for key, maximum in [('prompt', 4000), ('answer', 16000), ('metrics', 8000)]:
            if not isinstance(row[key], str) or len(row[key]) > maximum:
                raise ValueError('Unbounded replicated content')
        if any(type(row[key]) not in (int, float) or not math.isfinite(row[key]) or row[key] < 0 for key in ['created', 'updated']):
            raise ValueError('Invalid replicated timestamp')
        if not isinstance(json.loads(row['metrics']), dict):
            raise ValueError('Invalid replicated metrics')

    def receive(self, rows, page=None):
        if not isinstance(rows, list) or len(rows) > 50:
            raise ValueError('Invalid replica batch')
        for row in rows:
            self.validate(row)
        with self.connect() as db:
            for row in rows:
                db.execute('INSERT INTO replica_jobs VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET '
                           'agent=excluded.agent,prompt=excluded.prompt,answer=excluded.answer,state=excluded.state,'
                           'created=excluded.created,updated=excluded.updated,metrics=excluded.metrics '
                           'WHERE excluded.updated>=replica_jobs.updated',
                           [row[key] for key in FIELDS])
            if page is not None:
                offset, etag, next_offset = page
                db.execute('INSERT OR REPLACE INTO pages VALUES(?,?,?)', (offset, etag, next_offset))

    def history(self, agent):
        if agent not in FOUNDERS:
            raise ValueError('Unknown agent')
        with self.connect() as db:
            rows = {r['id']: dict(r) for r in db.execute('SELECT * FROM replica_jobs WHERE agent=? ORDER BY created DESC LIMIT 40', (agent,))}
            pending = db.execute("SELECT id FROM outbox WHERE agent=? AND status!='acked'", (agent,)).fetchall()
        for row in pending:
            rows.setdefault(row['id'], self.queued_job(row['id']))
        return sorted(rows.values(), key=lambda row: row['created'])[-40:]

    def pending(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM outbox WHERE status='queued' ORDER BY CASE agent WHEN 'karen' THEN 0 ELSE 1 END,created LIMIT 8")]

    def mark(self, request_id, status, error=None):
        with self.connect() as db:
            db.execute('UPDATE outbox SET status=?,error=? WHERE id=?', (status, error, request_id))

    def attempt(self, request_id):
        with self.connect() as db:
            db.execute('UPDATE outbox SET attempts=attempts+1 WHERE id=?', (request_id,))

    def cancel(self, request_id):
        identifier(request_id)
        with self.connect() as db:
            row = db.execute('SELECT attempts,status FROM outbox WHERE id=?', (request_id,)).fetchone()
            if row and row['status'] == 'queued':
                db.execute('UPDATE outbox SET cancel_requested=1,status=? WHERE id=?',
                           ('cancelled' if row['attempts'] == 0 else 'queued', request_id))
                return row['attempts'] == 0
        return False

    def page(self, offset):
        with self.connect() as db:
            row = db.execute('SELECT * FROM pages WHERE offset=?', (offset,)).fetchone()
        return dict(row) if row else None

    def counts(self):
        with self.connect() as db:
            return {row['status']: row['n'] for row in db.execute('SELECT status,count(*) AS n FROM outbox GROUP BY status')}

    def cancel_pending(self):
        with self.connect() as db:
            db.execute("UPDATE outbox SET cancel_requested=1,status=CASE WHEN attempts=0 THEN 'cancelled' ELSE 'queued' END WHERE status='queued'")
