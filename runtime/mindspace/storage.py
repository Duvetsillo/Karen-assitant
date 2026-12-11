"""New world state only. Existing personal memories and databases are untouched."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
import time
import uuid

from .registry import FOUNDERS


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def identifier(value):
    if not isinstance(value, str) or str(uuid.UUID(value)) != value:
        raise ValueError('Expected canonical UUID')
    return value


def validate_event(event, now):
    if set(event) != {'id', 'actor', 'recipient', 'correlation', 'text', 'expires', 'hops'}:
        raise ValueError('Invalid event schema')
    identifier(event['id'])
    identifier(event['correlation'])
    if event['actor'] not in FOUNDERS or event['recipient'] not in FOUNDERS or event['actor'] == event['recipient']:
        raise ValueError('Invalid participants')
    if (type(event['expires']) not in (int, float) or not now < event['expires'] <= now + 300 or
            type(event['hops']) is not int or not 0 <= event['hops'] <= 2 or
            not isinstance(event['text'], str) or not 0 < len(event['text'].strip()) <= 4000):
        raise ValueError('Expired or unbounded event')


class Database:
    def __init__(self, path):
        self.path = Path(path)
        if not self.path.parent.is_dir():
            raise ValueError('Create private data directory first')

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute('PRAGMA foreign_keys=ON')
            with connection:
                yield connection
        finally:
            connection.close()


class Audit(Database):
    """Metadata only, append-only by SQL contract; OS isolation is also required."""
    def __init__(self, path):
        super().__init__(path)
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS audit (
                    sequence INTEGER PRIMARY KEY, request_id TEXT, agent TEXT,
                    action TEXT, decision TEXT, fingerprint TEXT, at REAL, elapsed REAL);
                CREATE TABLE IF NOT EXISTS claims (id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL);
                CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
                    BEGIN SELECT RAISE(ABORT, 'append only'); END;
                CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit
                    BEGIN SELECT RAISE(ABORT, 'append only'); END;
            ''')

    def claim(self, request_id, agent, fingerprint, decision='permitted'):
        with self.connect() as db:
            db.execute('INSERT INTO claims VALUES (?,?)', (request_id, fingerprint))
            db.execute('INSERT INTO audit VALUES (NULL,?,?,?,?,?,?,?)',
                       (request_id, agent, 'chat.text', decision, fingerprint, time.time(), 0))

    def write(self, request_id, agent, action, decision, fingerprint='', elapsed=0):
        with self.connect() as db:
            db.execute('INSERT INTO audit VALUES (NULL,?,?,?,?,?,?,?)',
                       (request_id, agent, action, decision, fingerprint, time.time(), elapsed))

    def recent(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute('SELECT * FROM audit ORDER BY sequence DESC LIMIT 50')]


class World(Database):
    def __init__(self, path):
        super().__init__(path)
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, agent TEXT NOT NULL, prompt TEXT NOT NULL,
                    answer TEXT NOT NULL DEFAULT '', state TEXT NOT NULL,
                    created REAL NOT NULL, updated REAL NOT NULL, metrics TEXT NOT NULL DEFAULT '{}');
                CREATE INDEX IF NOT EXISTS jobs_agent_time ON jobs(agent, created);
                CREATE TABLE IF NOT EXISTS presence (agent TEXT PRIMARY KEY, room TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS events (
                    sequence INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL,
                    actor TEXT NOT NULL, recipient TEXT NOT NULL, correlation TEXT NOT NULL,
                    fingerprint TEXT NOT NULL, body TEXT NOT NULL, created REAL NOT NULL,
                    expires REAL NOT NULL, hops INTEGER NOT NULL);
            ''')
            db.execute("UPDATE jobs SET state='interrupted', updated=? WHERE state IN ('queued','running')",
                       (time.time(),))

    def submit(self, request_id, agent, text):
        identifier(request_id)
        if agent not in FOUNDERS or not isinstance(text, str) or not 0 < len(text.strip()) <= 4000:
            raise ValueError('Invalid chat')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM jobs WHERE id=?', (request_id,)).fetchone()
            if row:
                if row['agent'] != agent or row['prompt'] != text:
                    raise ValueError('Idempotency conflict')
                return dict(row), False
            if db.execute("SELECT 1 FROM jobs WHERE agent=? AND state IN ('queued','running')", (agent,)).fetchone():
                raise TimeoutError('Agent already has an active turn')
            if db.execute("SELECT count(*) FROM jobs WHERE state IN ('queued','running')").fetchone()[0] >= 8:
                raise TimeoutError('Queue full')
            now = time.time()
            db.execute('INSERT INTO jobs(id,agent,prompt,state,created,updated) VALUES (?,?,?,?,?,?)',
                       (request_id, agent, text, 'queued', now, now))
            return dict(db.execute('SELECT * FROM jobs WHERE id=?', (request_id,)).fetchone()), True

    def update(self, request_id, state, answer='', metrics=None):
        if state not in {'queued', 'running', 'complete', 'cancelled', 'failed'}:
            raise ValueError('Invalid state')
        with self.connect() as db:
            db.execute("UPDATE jobs SET state=?, answer=?, metrics=?, updated=? WHERE id=? AND state!='cancelled'",
                       (state, answer, canonical(metrics or {}), time.time(), request_id))

    def cancel(self, request_id):
        identifier(request_id)
        with self.connect() as db:
            db.execute("UPDATE jobs SET state='cancelled',updated=? WHERE id=? AND state IN ('queued','running')",
                       (time.time(), request_id))

    def history(self, agent):
        if agent not in FOUNDERS:
            raise ValueError('Unknown agent')
        with self.connect() as db:
            return [dict(r) for r in db.execute('SELECT * FROM jobs WHERE agent=? ORDER BY created DESC LIMIT 40',
                                               (agent,))][::-1]

    def active_jobs(self):
        """Read-only visual metadata; no prompts, responses or invented grouping."""
        with self.connect() as db:
            return [dict(row) for row in db.execute(
                "SELECT id,agent,state,id AS task_id FROM jobs WHERE state='running' LIMIT 8")]

    def context(self, agent, before):
        with self.connect() as db:
            rows = db.execute("SELECT prompt,answer FROM jobs WHERE agent=? AND created<? AND state='complete' "
                              'ORDER BY created DESC LIMIT 6', (agent, before)).fetchall()
        selected, size = [], 0
        for row in rows:
            size += len(row['prompt']) + len(row['answer'])
            if size > 10000:
                break
            selected[0:0] = [{'role': 'user', 'content': row['prompt']},
                             {'role': 'assistant', 'content': row['answer']}]
        return selected

    def move(self, agent, room, rooms):
        if agent not in FOUNDERS or room not in rooms:
            raise ValueError('Unknown agent or room')
        with self.connect() as db:
            db.execute('INSERT INTO presence VALUES (?,?) ON CONFLICT(agent) DO UPDATE SET room=excluded.room',
                       (agent, room))

    def locations(self):
        with self.connect() as db:
            return dict(db.execute('SELECT agent,room FROM presence'))

    def publish(self, event, now=None):
        now = time.time() if now is None else now
        validate_event(event, now)
        fingerprint = digest(event)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            previous = db.execute('SELECT fingerprint FROM events WHERE id=?', (event['id'],)).fetchone()
            if previous:
                if previous[0] != fingerprint:
                    raise ValueError('Idempotency conflict')
                return False
            if db.execute('SELECT count(*) FROM events WHERE actor=? AND created>?',
                          (event['actor'], now - 60)).fetchone()[0] >= 6:
                raise TimeoutError('Event rate limit')
            if db.execute('SELECT count(*) FROM events WHERE correlation=?',
                          (event['correlation'],)).fetchone()[0] >= 6:
                raise ValueError('Conversation turn limit')
            db.execute('INSERT INTO events VALUES(NULL,?,?,?,?,?,?,?,?,?)',
                       (event['id'], event['actor'], event['recipient'], event['correlation'], fingerprint,
                        event['text'], now, event['expires'], event['hops']))
        return True

    def events(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute(
                'SELECT sequence,id,actor,recipient,correlation,created,expires,hops FROM events '
                'ORDER BY sequence DESC LIMIT 50')]

    def export(self):
        # Explicit administrative export, not an agent memory-retrieval endpoint.
        with self.connect() as db:
            return {table: [dict(r) for r in db.execute('SELECT * FROM ' + table)]
                    for table in ('jobs', 'presence', 'events')}
