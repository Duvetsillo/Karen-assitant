"""Administrative backup/restore into new directories only. Never callable by agents."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_database(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('Database integrity check failed')


def backup(world, audit, stop, destination):
    if not stop.is_file() or not all(path.is_file() for path in (world, audit)):
        raise ValueError('Stop Mindspace and supply existing databases first')
    with closing(sqlite3.connect(world.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        if db.execute("SELECT count(*) FROM jobs WHERE state IN ('queued','running')").fetchone()[0]:
            raise ValueError('Wait for active operations to finish before backup')
    destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    manifest = {'schema': 1, 'files': {}}
    for name, source in [('world.sqlite', world), ('audit.sqlite', audit)]:
        target = destination / name
        with closing(sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            with closing(sqlite3.connect(target)) as snapshot:
                db.backup(snapshot)
        target.chmod(0o600)
        checked_database(target)
        manifest['files'][name] = checksum(target)
    (destination / 'STOP').touch(mode=0o600)
    (destination / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return manifest


def restore(source, destination):
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('schema') != 1 or set(manifest.get('files', {})) != {'world.sqlite', 'audit.sqlite'}:
        raise ValueError('Invalid backup manifest')
    # Validate everything before creating a destination; never overwrite data.
    for name, fingerprint in manifest['files'].items():
        path = source / name
        if path.is_symlink() or not path.is_file() or checksum(path) != fingerprint:
            raise ValueError('Backup hash mismatch')
        checked_database(path)
    destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    for name in manifest['files']:
        target = destination / name
        with target.open('xb') as handle:
            handle.write((source / name).read_bytes())
        target.chmod(0o600)
    (destination / 'STOP').touch(mode=0o600)
    return {'restored': True, 'stopped': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    save = commands.add_parser('backup')
    for name in ('world', 'audit', 'stop', 'destination'):
        save.add_argument('--' + name, type=Path, required=True)
    recover = commands.add_parser('restore')
    for name in ('source', 'destination'):
        recover.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'backup':
        result = backup(args.world, args.audit, args.stop, args.destination)
    else:
        result = restore(args.source, args.destination)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
