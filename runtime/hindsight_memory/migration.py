"""Resumable, one-operation Obsidian snapshot importer. No vault writes or LLM calls."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import ssl
import sys
import time
from urllib.parse import quote
import urllib.request
import urllib.error

from server_knowledge import SENSITIVE_PATH, SENSITIVE_TEXT
from .bulk_protocol import document_item, relative_note


class Migration:
    def __init__(self, state):
        self.state = Path(state)
        for path in (self.state, *self.state.parents):
            if path.is_symlink() or (path.exists() and getattr(path.lstat(), 'st_file_attributes', 0) & 0x400):
                raise ValueError('Migration state cannot use links')
        self.state.mkdir(mode=0o700, parents=True, exist_ok=True)
        (self.state / 'snapshots').mkdir(mode=0o700, exist_ok=True)
        self.database = self.state / 'migration.sqlite'
        if self.database.is_symlink():
            raise ValueError('Migration database cannot be linked')
        with closing(self.connect()) as db, db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if tables - {'records', 'meta'}:
                raise ValueError('Foreign database is not migration state')
            db.executescript('''CREATE TABLE IF NOT EXISTS records (
                id TEXT PRIMARY KEY,path TEXT NOT NULL,sha256 TEXT,operation TEXT,snapshot TEXT,
                status TEXT NOT NULL,reason TEXT,updated REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT);''')

    def connect(self):
        db = sqlite3.connect(self.database, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def prepare(self, vault, index):
        vault, index = Path(vault).resolve(strict=True), Path(index)
        if self.state.resolve().is_relative_to(vault):
            raise ValueError('Migration state must be outside the vault')
        for part in (index, *index.parents):
            if part.is_symlink():
                raise ValueError('Source index cannot be linked')
        with closing(sqlite3.connect(index.resolve().as_uri() + '?mode=ro', uri=True)) as source:
            rows = source.execute('SELECT path,digest,modified FROM notes ORDER BY path').fetchall()
        started = time.time()
        for relative, digest, modified in rows:
            identity = hashlib.sha256((relative + '\0' + digest).encode()).hexdigest()
            with closing(self.connect()) as db:
                if db.execute('SELECT 1 FROM records WHERE id=?', (identity,)).fetchone():
                    continue
            status, reason, snapshot, operation = 'blocked', 'invalid_path', None, None
            try:
                relative_note(relative)
                reason = 'excluded_path'
                if SENSITIVE_PATH.search(relative):
                    raise ValueError('excluded_path')
                path = vault.joinpath(*relative.split('/'))
                reason = 'unavailable_or_linked_source'
                if not path.resolve().is_relative_to(vault):
                    raise ValueError('outside_vault')
                for part in (path, *path.parents):
                    if part.is_symlink() or getattr(part.lstat(), 'st_file_attributes', 0) & 0x400:
                        raise ValueError('linked_source')
                reason = 'source_too_large'
                if path.stat().st_size > 512 * 1024:
                    raise ValueError('source_too_large')
                raw = path.read_bytes()
                reason = 'changed_since_indexing'
                if hashlib.sha256(raw).hexdigest() != digest:
                    raise ValueError('changed_since_indexing')
                reason = 'invalid_encoding'
                content = raw.decode('utf-8')
                reason = 'sensitive_source'
                if SENSITIVE_TEXT.search(content):
                    raise ValueError('sensitive_source')
                record = {'path': relative, 'content': content, 'source_sha256': digest,
                          'timestamp': datetime.fromtimestamp(modified, timezone.utc).isoformat()}
                reason = 'empty_or_secret_pattern'
                _, operation = document_item(record)
                snapshot = identity + '.json'
                data = json.dumps(record, ensure_ascii=False).encode()
                target = self.state / 'snapshots' / snapshot
                if target.exists():
                    if target.is_symlink() or target.read_bytes() != data:
                        raise ValueError('Snapshot differs')
                else:
                    with target.open('xb') as stream:
                        stream.write(data)
                target.chmod(0o600)
                status, reason = 'pending', None
            except (ValueError, OSError, UnicodeError, TypeError):
                # Never persist the rejected content or exception text (may contain secrets).
                pass
            with closing(self.connect()) as db, db:
                db.execute('INSERT OR IGNORE INTO records VALUES(?,?,?,?,?,?,?,?)',
                           (identity, relative, digest, operation, snapshot, status, reason, time.time()))
        with closing(self.connect()) as db, db:
            db.execute('INSERT OR REPLACE INTO meta VALUES(?,?)', ('prepared_at', str(started)))
            db.execute('INSERT OR REPLACE INTO meta VALUES(?,?)', ('indexed_notes', str(len(rows))))
        return self.summary(write=True)

    def summary(self, write=False):
        with closing(self.connect()) as db:
            counts = dict(db.execute('SELECT status,count(*) FROM records GROUP BY status'))
            meta = dict(db.execute('SELECT key,value FROM meta'))
        value = {'counts': counts, 'meta': meta, 'updated': time.time(), 'mode': 'documents_without_llm'}
        if write:
            temporary = self.state / 'progress.tmp'
            temporary.write_text(json.dumps(value, indent=2))
            os.replace(temporary, self.state / 'progress.json')
        return value

    def update(self, identity, status, reason=None):
        with closing(self.connect()) as db, db:
            db.execute('UPDATE records SET status=?,reason=?,updated=? WHERE id=?',
                       (status, reason, time.time(), identity))
        self.summary(write=True)

    def run(self, transport, poll=1):
        with closing(self.connect()) as db:
            if db.execute("SELECT 1 FROM records WHERE status='error' LIMIT 1").fetchone():
                raise ValueError('Resolve migration integrity errors before resuming')
        while not (self.state / 'STOP').exists():
            with closing(self.connect()) as db:
                row = db.execute("SELECT * FROM records WHERE status IN ('pending','submitted') ORDER BY rowid LIMIT 1").fetchone()
            if row is None:
                return self.summary(write=True)
            record = json.loads((self.state / 'snapshots' / row['snapshot']).read_text(encoding='utf-8'))
            item, operation = document_item(record)
            if operation != row['operation']:
                raise ValueError('Snapshot operation identity differs')
            if row['status'] == 'pending':
                # Stable UUID makes retry after lost acknowledgement safe.
                transport.request('/migration/obsidian/retain', record)
                self.update(row['id'], 'submitted')
            while not (self.state / 'STOP').exists():
                state = transport.request('/migration/obsidian/operations/' + operation)
                if state.get('status') == 'completed':
                    break
                if state.get('status') in {'failed', 'cancelled'}:
                    self.update(row['id'], 'error', 'upstream_failed')
                    raise ValueError('Migration operation failed; inspect protected status')
                time.sleep(poll)
            if (self.state / 'STOP').exists():
                return self.summary(write=True)
            stored = transport.request('/migration/obsidian/documents/' + quote(item['document_id'], safe=''))
            metadata = stored.get('document_metadata') or {}
            text = stored.get('original_text')
            if (not isinstance(text, str) or hashlib.sha256(text.encode()).hexdigest() != record['source_sha256'] or
                    any(metadata.get(key) != value for key, value in item['metadata'].items())):
                self.update(row['id'], 'error', 'stored_document_differs')
                raise ValueError('Stored source checksum or provenance differs')
            self.update(row['id'], 'verified')
        return self.summary(write=True)


class Transport:
    def __init__(self, key, ca):
        self.key = Path(key).read_text().strip()
        if len(self.key) < 32:
            raise ValueError('Missing scoped importer credential')
        self.context = ssl.create_default_context(cafile=str(ca))

    def request(self, path, body=None, method=None):
        if not path.startswith('/migration/obsidian/'):
            raise ValueError('Unregistered migration path')
        request = urllib.request.Request('https://192.168.100.115:19443' + path,
            data=None if body is None else json.dumps(body, ensure_ascii=False).encode(), method=method,
            headers={'Authorization': 'Bearer ' + self.key, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, context=self.context, timeout=60) as response:
            raw = response.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024:
                raise ValueError('Response exceeds budget')
            return json.loads(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, required=True)
    commands = parser.add_subparsers(dest='command', required=True)
    prepare = commands.add_parser('prepare')
    prepare.add_argument('--vault', type=Path, required=True)
    prepare.add_argument('--index', type=Path, required=True)
    run = commands.add_parser('run')
    run.add_argument('--key', type=Path, required=True)
    run.add_argument('--ca', type=Path, required=True)
    commands.add_parser('status')
    args = parser.parse_args()
    migration = Migration(args.state)
    if args.command == 'prepare':
        result = migration.prepare(args.vault, args.index)
    elif args.command == 'run':
        try:
            result = migration.run(Transport(args.key, args.ca), poll=0.2)
        except (ValueError, urllib.error.HTTPError) as error:
            migration.summary()
            if isinstance(error, urllib.error.HTTPError) and error.code in {429, 500, 502, 503, 504}:
                raise SystemExit(1) from None
            print('Migration halted; inspect protected progress and configuration.')
            raise SystemExit(78) from None
    else:
        result = migration.summary()
    print(json.dumps(result))


if __name__ == '__main__':
    main()
