"""Root-only online snapshots; restoration must keep Browser Guardian stopped."""
import hashlib
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import sys


def snapshot(root, destination):
    root, destination = Path(root), Path(destination)
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    hashes = {}
    for directory in ['browser-data', 'browser-security']:
        if not (root / directory).exists():
            continue
        (destination / directory).mkdir(mode=0o700)
        for source in (root / directory).glob('*.sqlite'):
            if source.is_symlink():
                raise ValueError('Unexpected database symlink')
            target = destination / directory / source.name
            with closing(sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True)) as reader:
                with closing(sqlite3.connect(target)) as writer:
                    reader.backup(writer)
                    if writer.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                        raise ValueError('Snapshot integrity failed')
            target.chmod(0o600)
            hashes[str(target.relative_to(destination))] = hashlib.sha256(target.read_bytes()).hexdigest()
    for name in ['browser-policy.json', 'browser-control/STOP', 'browser-security/STOP']:
        source = root / name
        if source.exists():
            target = destination / name
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            shutil.copyfile(source, target); target.chmod(0o600)
            hashes[name] = hashlib.sha256(target.read_bytes()).hexdigest()
    manifest = destination / 'manifest.json'
    manifest.write_text(json.dumps({'files': hashes, 'restore_requires_stop': True,
        'cross_database_atomic': False}, indent=2), encoding='utf-8')
    manifest.chmod(0o600)
    return len(hashes)


if __name__ == '__main__':
    print(json.dumps({'browser_backup_files': snapshot('/opt/karen-hindsight', sys.argv[1])}))
