"""Stage one explicitly selected, already authorized indexed note for review."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

from .guard import retain_item
from server_knowledge import SENSITIVE_PATH, SENSITIVE_TEXT


def stage_server_note(vault, index, relative, heading=None):
    """Read one existing authorized index entry; never refresh the server index."""
    vault, index = Path(vault), Path(index)
    parts = relative.replace('\\', '/').split('/')
    if not parts or any(p in {'', '.', '..'} or p.startswith('.') for p in parts) or SENSITIVE_PATH.search(relative):
        raise PermissionError('Note path is outside the source policy')
    source = vault.joinpath(*parts)
    if not source.resolve().is_relative_to(vault.resolve()):
        raise PermissionError('Note path escapes the vault')
    for path in (source, *source.parents, index, *index.parents):
        if path.is_symlink() or getattr(path.lstat(), 'st_file_attributes', 0) & 0x400:
            raise PermissionError('Linked memory sources are forbidden')
    if not source.is_file() or source.stat().st_size > 512 * 1024:
        raise PermissionError('Source note unavailable')
    raw = source.read_bytes()
    if SENSITIVE_TEXT.search(raw.decode('utf-8-sig')):
        raise PermissionError('Source excluded by existing sensitive-content policy')
    with closing(sqlite3.connect(index.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        row = db.execute('SELECT digest,modified FROM notes WHERE path=?', (relative,)).fetchone()
        if row is None or row[0] != hashlib.sha256(raw).hexdigest():
            raise PermissionError('Note is unindexed or changed since indexing')
        query = 'SELECT heading,body FROM fragments WHERE path=?'
        params = [relative]
        if heading is not None:
            query += ' AND heading=?'; params.append(heading)
        fragments = db.execute(query, params).fetchmany(51)
    if len(fragments) > 50:
        raise ValueError('Select a smaller explicit source section')
    if not fragments:
        raise PermissionError('No authorized indexed section')
    record = {'id': relative + ('#' + heading if heading else ''),
              'content': '\n\n'.join(text for _, text in fragments),
              'source': 'obsidian-index:' + relative,
              'timestamp': datetime.fromtimestamp(row[1], timezone.utc).isoformat(),
              'author': 'Obsidian source; authorship unverified', 'reviewed': True}
    retain_item(record)
    record['reviewed'] = False
    return record


def stage_note(catalog, path, timestamp, author):
    # Reuse current server filtering and policy; no vault scan or new folder scope.
    preview = catalog.preview('obsidian', path)
    record = {'id': path, 'content': preview['text'], 'source': 'obsidian-index:' + preview['path'],
              'timestamp': timestamp, 'author': author, 'reviewed': True}
    retain_item(record)
    record['reviewed'] = False
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('note')
    parser.add_argument('--timestamp', help='Verified source date including timezone (PC index)')
    parser.add_argument('--author', help='Source author (PC index)')
    parser.add_argument('--server-index', type=Path)
    parser.add_argument('--vault', type=Path)
    parser.add_argument('--heading')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.server_index:
        if args.vault is None:
            parser.error('Provide the existing server vault; no discovery or indexing is performed')
        vault = args.vault.resolve(strict=True)
        record = stage_server_note(vault, args.server_index, args.note, args.heading)
    else:
        from mindspace.library import LibraryCatalog
        catalog = LibraryCatalog.from_environment()
        source = catalog.sources.get('obsidian')
        if source is None or not args.timestamp or not args.author:
            parser.error('Existing integration, original timestamp and author are required')
        vault, _ = source.policy()
        record = stage_note(catalog, args.note, args.timestamp, args.author)
    destination = args.output.resolve()
    if destination.is_relative_to(vault):
        parser.error('Review files must stay outside the vault; NoteGuardian owns vault writes')
    # Never overwrite a note or an earlier review file.
    with args.output.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + '\n')
    print('Staged for review; nothing sent to Hindsight and no vault writes.')


if __name__ == '__main__':
    main()
