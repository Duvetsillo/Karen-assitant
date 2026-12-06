"""Synthetic note authority tests, temporary Linux directories only."""
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
import uuid
from mindspace.note_guardian import NoteGuardian


@unittest.skipUnless(os.open in os.supports_dir_fd and hasattr(os, 'O_NOFOLLOW'), 'Linux note authority')
class NoteAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.inbox = self.root / 'inbox'
        self.state = self.root / 'state'
        self.inbox.mkdir(); self.state.mkdir()
        self.guardian = NoteGuardian(self.state, self.inbox, 1000)
        self.addCleanup(lambda: self.guardian.close())
        self.request = {'operation': 'propose', 'id': str(uuid.uuid4()), 'content': '# Synthetic note\nObservation only.\n'}

    def propose(self):
        return self.guardian.handle(1000, self.request)

    def approval(self, proposal):
        return {'operation': 'approve', 'id': proposal['id'], 'fingerprint': proposal['fingerprint']}

    def test_proposal_is_not_write_and_only_admin_can_approve(self):
        proposal = self.propose()
        self.assertFalse(proposal['written'])
        self.assertEqual(list(self.inbox.iterdir()), [])
        with self.assertRaises(PermissionError):
            self.guardian.handle(1000, self.approval(proposal))
        result = self.guardian.handle(0, self.approval(proposal))
        self.assertTrue(result['created'])
        self.assertFalse(result['synchronized'])
        self.assertEqual((self.inbox / result['filename']).read_text(), self.request['content'])

    def test_identity_hash_and_arguments_cannot_be_replaced(self):
        proposal = self.propose()
        for value in ({**self.request, 'agent': 'root'}, {**self.request, 'path': '../outside'},
                      {**self.request, 'content': 'modified'}):
            with self.assertRaises((PermissionError, ValueError)):
                self.guardian.handle(1000, value)
        with self.assertRaises(PermissionError):
            self.guardian.handle(1001, self.request)
        with self.assertRaises(PermissionError):
            self.guardian.handle(0, {**self.approval(proposal), 'fingerprint': 'bad'})

    def test_expired_and_consumed_approvals_fail(self):
        proposal = self.propose()
        self.guardian.handle(0, self.approval(proposal))
        with self.assertRaises(PermissionError):
            self.guardian.handle(0, self.approval(proposal))
        self.request['id'] = str(uuid.uuid4())
        proposal = self.propose()
        with self.guardian.db() as db:
            db.execute('UPDATE proposals SET expires=? WHERE id=?', (time.time()-1, proposal['id']))
        with self.assertRaises(PermissionError):
            self.guardian.handle(0, self.approval(proposal))

    def test_stop_and_audit_failure_prevent_write(self):
        proposal = self.propose()
        (self.state / 'STOP').touch()
        with self.assertRaises(PermissionError):
            self.guardian.handle(0, self.approval(proposal))
        (self.state / 'STOP').unlink()
        self.guardian.audit.path = self.state / 'missing' / 'audit.sqlite'
        with self.assertRaises(sqlite3.Error):
            self.guardian.handle(0, self.approval(proposal))
        self.assertEqual(list(self.inbox.iterdir()), [])

    def test_restart_retains_approval_and_never_overwrites_existing_note(self):
        proposal = self.propose()
        target = self.inbox / (proposal['id']+'.md')
        target.write_text('preserve')
        self.guardian.close()
        self.guardian = NoteGuardian(self.state, self.inbox, 1000)
        with self.assertRaises(FileExistsError):
            self.guardian.handle(0, self.approval(proposal))
        self.assertEqual(target.read_text(), 'preserve')
        with self.assertRaises(PermissionError):
            self.guardian.handle(0, self.approval(proposal))
