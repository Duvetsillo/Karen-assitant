"""Keep the Hindsight document bank equal to the Obsidian vault.

One bounded round per run: upload new and changed notes, verify each stored
copy, then remove superseded and deleted versions. The vault is never written.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time
import urllib.error
from datetime import datetime, timezone
from urllib.parse import quote

from server_knowledge import SENSITIVE_PATH, SENSITIVE_TEXT, vault_files
from .bulk_protocol import document_item
from .migration import Transport

ROUTE = '/migration/obsidian/'
MAX_NOTE = 512 * 1024


class SyncError(Exception):
    pass


def read_note(path, relative):
    """Return the upload record, or raise ValueError with a reason and no content."""
    if path.is_symlink() or SENSITIVE_PATH.search(relative):
        raise ValueError('excluded_path')
    if path.stat().st_size > MAX_NOTE:
        raise ValueError('too_large')
    raw = path.read_bytes()
    try:
        content = raw.decode('utf-8')
    except UnicodeError:
        raise ValueError('invalid_encoding') from None
    if not content.strip():
        raise ValueError('empty')
    if SENSITIVE_TEXT.search(content):
        raise ValueError('sensitive')
    record = {'path': relative, 'content': content, 'source_sha256': hashlib.sha256(raw).hexdigest(),
              'timestamp': datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()}
    try:
        document_item(record)
    except ValueError:
        raise ValueError('secret_pattern_or_path') from None
    return record


def document_id(record):
    return document_item(record)[0]['document_id']


class Sync:
    def __init__(self, state, vault):
        self.state, self.vault = Path(state), Path(vault).resolve(strict=True)
        if self.state.resolve().is_relative_to(self.vault):
            raise ValueError('Sync state must be outside the vault')
        with closing(self.connect()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS documents(
                id TEXT PRIMARY KEY, path TEXT NOT NULL, updated REAL NOT NULL)''')
            self.seed(db)

    def connect(self):
        return sqlite3.connect(self.state / 'sync.sqlite', timeout=10)

    def seed(self, db):
        """Adopt the verified 2026-12-12 snapshot instead of uploading it again."""
        snapshot = self.state / 'migration.sqlite'
        if db.execute('SELECT 1 FROM documents LIMIT 1').fetchone() or not snapshot.is_file():
            return
        with closing(sqlite3.connect(snapshot.resolve().as_uri() + '?mode=ro', uri=True)) as old:
            rows = old.execute("SELECT path,sha256 FROM records WHERE status='verified'").fetchall()
        db.executemany('INSERT INTO documents VALUES(?,?,?)',
                       [('obsidian/' + path + '@' + digest, path, time.time()) for path, digest in rows])

    def scan(self):
        wanted, skipped = {}, {}
        for path, relative in vault_files(self.vault):
            if not path.name.lower().endswith('.md') or path.name.startswith('.'):
                continue
            try:
                wanted[document_id(read_note(path, relative))] = (path, relative)
            except (ValueError, OSError) as error:
                reason = str(error) if isinstance(error, ValueError) else 'unavailable'
                skipped[reason] = skipped.get(reason, 0) + 1
        return wanted, skipped

    def upload(self, transport, identifier, path, relative, poll, patience):
        try:
            record = read_note(path, relative)
        except (ValueError, OSError):
            return False
        item, operation = document_item(record)
        if item['document_id'] != identifier:
            return False  # Edited since the scan. The next round takes the new version.
        transport.request(ROUTE + 'retain', record)
        deadline = time.monotonic() + patience
        while True:
            status = transport.request(ROUTE + 'operations/' + operation).get('status')
            if status == 'completed':
                break
            if status in {'failed', 'cancelled'}:
                # Clear the operation so that the next round can submit it again.
                self.delete(transport, identifier)
                raise SyncError('upstream_failed')
            if time.monotonic() > deadline:
                raise SyncError('upstream_slow')
            time.sleep(poll)
        stored = transport.request(ROUTE + 'documents/' + quote(identifier, safe=''))
        text = stored.get('original_text')
        if not isinstance(text, str) or hashlib.sha256(text.encode()).hexdigest() != record['source_sha256']:
            self.delete(transport, identifier)
            raise SyncError('stored_document_differs')
        return True

    @staticmethod
    def delete(transport, identifier):
        transport.request(ROUTE + 'documents/' + quote(identifier, safe=''), method='DELETE')

    def run(self, transport, poll=.3, patience=120, budget=1500, allow_removals=False):
        started = time.monotonic()
        wanted, skipped = self.scan()
        with closing(self.connect()) as db:
            known = dict(db.execute('SELECT id,path FROM documents'))
        paths = {relative for _, relative in wanted.values()}
        gone = {path for path in known.values() if path not in paths}
        result = {'notes': len(wanted), 'skipped': skipped, 'uploaded': 0, 'removed': 0, 'failed': 0, 'halted': None}
        # An unmounted or half-synchronized replica looks like a mass deletion.
        if not wanted or (len(gone) > max(25, len(set(known.values())) // 10) and not allow_removals):
            result['halted'] = 'too_many_missing_notes'
            return self.report(result, known, wanted)
        for identifier, (path, relative) in wanted.items():
            if identifier in known:
                continue
            if time.monotonic() - started > budget:
                break
            try:
                if not self.upload(transport, identifier, path, relative, poll, patience):
                    continue
            except SyncError:
                result['failed'] += 1
                if result['failed'] >= 5:
                    break
                continue
            known[identifier] = relative
            with closing(self.connect()) as db, db:
                db.execute('INSERT OR REPLACE INTO documents VALUES(?,?,?)', (identifier, relative, time.time()))
            result['uploaded'] += 1
        current = {known[identifier] for identifier in wanted if identifier in known}
        for identifier, relative in list(known.items()):
            # Keep the previous version until its replacement is verified.
            if identifier in wanted or (relative in paths and relative not in current):
                continue
            self.delete(transport, identifier)
            del known[identifier]
            with closing(self.connect()) as db, db:
                db.execute('DELETE FROM documents WHERE id=?', (identifier,))
            result['removed'] += 1
        return self.report(result, known, wanted)

    def report(self, result, known, wanted):
        result['pending'] = sum(identifier not in known for identifier in wanted)
        result['stored'] = len(known)
        result['updated'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
        temporary = self.state / 'sync-status.tmp'
        temporary.write_text(json.dumps(result, indent=2))
        os.replace(temporary, self.state / 'sync-status.json')
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--vault', type=Path, required=True)
    parser.add_argument('--key', type=Path)
    parser.add_argument('--ca', type=Path)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--allow-removals', action='store_true')
    args = parser.parse_args()
    sync = Sync(args.state, args.vault)
    if args.dry_run:
        wanted, skipped = sync.scan()
        with closing(sync.connect()) as db:
            known = {row[0] for row in db.execute('SELECT id FROM documents')}
        print(json.dumps({'notes': len(wanted), 'skipped': skipped, 'upload': len(wanted.keys() - known),
                          'remove': len(known - wanted.keys())}))
        return
    if not args.key or not args.ca:
        parser.error('--key and --ca are required')
    try:
        result = sync.run(Transport(args.key, args.ca), allow_removals=args.allow_removals)
    except urllib.error.HTTPError as error:
        print(json.dumps({'error': 'gateway_rejected', 'status': error.code}))
        raise SystemExit(1) from None
    except OSError:
        print(json.dumps({'error': 'gateway_unavailable'}))
        raise SystemExit(1) from None
    print(json.dumps(result))
    if result['halted'] or result['failed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
