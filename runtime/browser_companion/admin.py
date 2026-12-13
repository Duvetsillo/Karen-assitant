"""Root-only device provisioning. Never prints credentials or activates capture."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import time
import uuid

from .server import validate_config


def make_device(policy, extension_id, label, domains, scopes, days, now=None):
    if not re.fullmatch('[a-p]{32}', extension_id) or type(days) is not int or not 1 <= days <= 365:
        raise ValueError('Exact extension identity and bounded lifetime required')
    updated = json.loads(json.dumps(policy))
    if any(row['label'] == label for row in updated['devices'].values()):
        raise ValueError('Existing labeled device preserved; revoke before replacing')
    identifier, key = str(uuid.uuid4()), secrets.token_urlsafe(48)
    grant = {'origin': 'chrome-extension://' + extension_id, 'label': label,
        'domains': list(domains), 'scopes': list(scopes), 'expires': (time.time() if now is None else now) + days * 86400,
        'key_hash': hashlib.sha256(key.encode()).hexdigest()}
    updated['devices'][identifier] = grant
    validate_config({field: updated[field] for field in ['devices', 'projects', 'retention_days']})
    pairing = {'id': identifier, 'key': key, 'endpoint': updated['origin'], 'origin': grant['origin'],
               'domains': grant['domains'], 'scopes': grant['scopes'], 'expires': grant['expires'], 'capture_active': False}
    return updated, pairing


def private_file(path, content):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
        stream.write(content); stream.flush(); os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extension-id', required=True)
    parser.add_argument('--label', required=True)
    parser.add_argument('--domain', action='append', required=True)
    parser.add_argument('--source', action='append', required=True, choices=['manual', 'history', 'bookmark'])
    parser.add_argument('--days', type=int, default=90)
    args = parser.parse_args()
    if not hasattr(os, 'geteuid') or os.geteuid() != 0:
        raise PermissionError('Provisioning requires the services host administrator')
    import fcntl
    root = Path('/opt/karen-hindsight')
    path = root / 'browser-policy.json'
    descriptor = os.open(path, os.O_RDWR | os.O_NOFOLLOW)
    with os.fdopen(descriptor, 'r+', encoding='utf-8') as stream:
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        info = os.fstat(stream.fileno())
        if info.st_uid != 0 or info.st_mode & 0o022:
            raise PermissionError('Policy must be root-owned and not writable by services')
        original = stream.read()
        updated, pairing = make_device(json.loads(original), args.extension_id, args.label, args.domain, args.source, args.days)
        directory = root / 'browser-pairing'
        directory.mkdir(mode=0o700, exist_ok=True)
        if directory.is_symlink() or directory.stat().st_uid != 0 or directory.stat().st_mode & 0o077:
            raise PermissionError('Private pairing directory required')
        private_file(directory / ('before-' + pairing['id'] + '.json'), original)
        destination = directory / ('device-' + pairing['id'] + '.json')
        private_file(destination, json.dumps(pairing, indent=2))
        # Preserve the inode mounted read-only into the two isolated services.
        stream.seek(0); stream.write(json.dumps(updated, indent=2)); stream.truncate(); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({'id': pairing['id'], 'private_pairing_file': str(destination), 'capture_active': False}))


if __name__ == '__main__':
    main()
