"""Linux note broker: agent proposals, root-only exact approval, create-only writes.

Peer credentials come from the kernel, not JSON. No HTTP, shell, LLM policy or
client-provided paths. Approval and writing share one deterministic service.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import socket
import socketserver
import sqlite3
import struct
import threading
import time
import uuid

from .notes import create_note
from .storage import Audit, canonical, identifier
from server_knowledge import SENSITIVE_TEXT


class NoteGuardian:
    action = 'note.create'
    destination = 'Karen Inbox'

    def __init__(self, state, inbox, agent_uid):
        self.state, self.inbox, self.agent_uid = Path(state), Path(inbox), agent_uid
        if not self.state.is_dir() or self.inbox.is_symlink():
            raise ValueError('Invalid trusted directories')
        self.directory_fd = os.open(self.inbox, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        self.audit = Audit(self.state / 'audit.sqlite')
        self.lock = threading.Lock()
        with closing(self.db()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS proposals '
                       '(id TEXT PRIMARY KEY, fingerprint TEXT, content TEXT, expires REAL, state TEXT)')

    def db(self):
        # Explicit closing is done by each caller, in addition to transactions.
        return sqlite3.connect(self.state / 'proposals.sqlite', timeout=5)

    def close(self):
        os.close(self.directory_fd)

    def stopped(self):
        return (self.state / 'STOP').exists()

    def handle(self, peer_uid, request):
        with self.lock:
            if peer_uid not in {0, self.agent_uid}:
                raise PermissionError('Peer denied')
            if self.stopped():
                raise PermissionError('Writer stopped')
            operation = request.get('operation')
            if operation == 'propose' and set(request) == {'operation', 'id', 'content'}:
                return self.propose(request)
            if operation == 'inspect' and set(request) == {'operation', 'id'} and peer_uid == 0:
                db = self.db()
                try:
                    row = db.execute('SELECT * FROM proposals WHERE id=?', (identifier(request['id']),)).fetchone()
                    if row is None:
                        raise ValueError('Unknown proposal')
                    return dict(zip(('id', 'fingerprint', 'content', 'expires', 'state'), row))
                finally:
                    db.close()
            if operation == 'approve' and set(request) == {'operation', 'id', 'fingerprint'} and peer_uid == 0:
                return self.approve(request)
            raise PermissionError('Operation denied')

    def propose(self, request):
        note_id, content = identifier(request['id']), request['content']
        if (not isinstance(content, str) or not content.strip() or len(content.encode('utf-8')) > 65536 or
                '\x00' in content or SENSITIVE_TEXT.search(content)):
            raise ValueError('Invalid or sensitive note')
        fingerprint = hashlib.sha256(canonical({'agent': 'karen', 'action': self.action,
            'destination': self.destination, 'id': note_id, 'content': content}).encode()).hexdigest()
        db = self.db()
        try:
            with db:
                row = db.execute('SELECT fingerprint,state FROM proposals WHERE id=?', (note_id,)).fetchone()
                if row:
                    if row[0] != fingerprint:
                        raise ValueError('Idempotency conflict')
                    return {'id': note_id, 'fingerprint': fingerprint, 'state': row[1], 'written': row[1]=='complete'}
                if db.execute('SELECT count(*) FROM proposals WHERE expires>?', (time.time(),)).fetchone()[0] >= 6:
                    raise PermissionError('Proposal budget exceeded')
                self.audit.write(note_id, 'karen', self.action, 'approval_required', fingerprint)
                db.execute('INSERT INTO proposals VALUES (?,?,?,?,?)',
                           (note_id, fingerprint, content, time.time() + 300, 'pending'))
            return {'id': note_id, 'fingerprint': fingerprint, 'state': 'pending', 'written': False}
        finally:
            db.close()

    def approve(self, request):
        note_id = identifier(request['id'])
        db = self.db()
        try:
            with db:
                row = db.execute('SELECT fingerprint,content,expires,state FROM proposals WHERE id=?', (note_id,)).fetchone()
                if not row or row[0] != request['fingerprint'] or row[2] <= time.time() or row[3] != 'pending':
                    raise PermissionError('Approval mismatch, expired or consumed')
                # Consume before filesystem I/O. Never replay uncertain effects.
                self.audit.write(note_id, 'karen', self.action, 'approved', row[0])
                db.execute("UPDATE proposals SET state='consumed' WHERE id=?", (note_id,))
            try:
                # Syncthing needs to read the note. Parent traversal is restricted
                # to authorized vault readers; no additional vault access is given.
                result = self.execute(note_id, row[1])
                self.audit.write(note_id, 'karen', self.action, 'complete', row[0])
                with db:
                    db.execute("UPDATE proposals SET state='complete' WHERE id=?", (note_id,))
                return result
            except BaseException:
                self.audit.write(note_id, 'karen', self.action, 'uncertain', row[0])
                raise
        finally:
            db.close()

    def execute(self, note_id, content):
        return create_note(self.directory_fd, note_id, content, mode=0o644)


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(5)
        uid = struct.unpack('3i', self.connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1]
        try:
            line = self.rfile.readline(70001)
            if len(line) > 70000 or not line.endswith(b'\n'):
                raise ValueError('Invalid frame')
            request = json.loads(line)
            if not isinstance(request, dict):
                raise ValueError('Expected object')
            result = self.server.guardian.handle(uid, request)
            response = {'ok': True, 'result': result}
        except Exception:
            try:
                self.server.guardian.audit.write('', '', self.server.guardian.action + '.request', 'denied')
            except (OSError, sqlite3.Error):
                pass
            response = {'ok': False, 'error': 'note_operation_denied'}
        self.wfile.write(json.dumps(response).encode() + b'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--socket', type=Path, required=True)
    parser.add_argument('--state', type=Path)
    parser.add_argument('--inbox', type=Path)
    parser.add_argument('--agent-uid', type=int)
    parser.add_argument('command', choices=['serve', 'request'])
    args = parser.parse_args()
    if args.command == 'request':
        import sys
        data = sys.stdin.buffer.read(70001)
        if len(data) > 70000:
            raise ValueError('Excessive request')
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(10)
            client.connect(str(args.socket))
            client.sendall(data.rstrip(b'\n') + b'\n')
            with client.makefile('rb') as reader:
                response = reader.readline(100000)
                sys.stdout.buffer.write(response)
        return
    if args.state is None or args.inbox is None or args.agent_uid is None:
        parser.error('serve requires state, inbox and agent UID')
    guardian = NoteGuardian(args.state, args.inbox, args.agent_uid)
    # Never delete an existing socket blindly; administration owns recovery.
    with socketserver.UnixStreamServer(str(args.socket), Handler) as server:
        server.guardian = guardian
        os.chmod(args.socket, 0o660)
        try:
            server.serve_forever()
        finally:
            guardian.close()


if __name__ == '__main__':
    main()
