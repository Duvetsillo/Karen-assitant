"""No real calendar writes; temporary exact-approval authority and fake writer."""
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock
import uuid
from mindspace.calendar_guardian import CalendarGuardian, validate_event


class EventValidationTests(unittest.TestCase):
    event = {'calendar':'Fixture', 'title':'Synthetic', 'start':'2030-01-01T10:00:00-04:00',
             'end':'2030-01-01T11:00:00-04:00'}

    def test_strict_fields_and_dates(self):
        self.assertEqual(validate_event(json.dumps(self.event)),self.event)
        for patch in [{'url':'https://invalid'}, {'start':'tomorrow'}, {'end':'2030-01-01T09:00:00-04:00'},
                      {'start':'2030-01-01T10:00:00'}, {'title':'bad\nvalue'}]:
            with self.assertRaises(ValueError):validate_event(json.dumps({**self.event,**patch}))


@unittest.skipUnless(hasattr(os,'O_NOFOLLOW') and hasattr(os,'O_DIRECTORY'),'Linux authority')
class CalendarAuthorityTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.writer=Mock(return_value={'created':True})
        self.guardian=CalendarGuardian(Path(temp.name),1000,self.writer)
        self.addCleanup(self.guardian.close)
        self.request={'operation':'propose','id':str(uuid.uuid4()),'content':json.dumps(EventValidationTests.event)}

    def approval(self):
        proposal=self.guardian.handle(1000,self.request)
        return {'operation':'approve','id':proposal['id'],'fingerprint':proposal['fingerprint']}

    def test_no_self_approval_and_single_use(self):
        approval=self.approval();self.writer.assert_not_called()
        with self.assertRaises(PermissionError):self.guardian.handle(1000,approval)
        self.assertTrue(self.guardian.handle(0,approval)['created'])
        with self.assertRaises(PermissionError):self.guardian.handle(0,approval)
        self.writer.assert_called_once_with(EventValidationTests.event)

    def test_wrong_hash_and_expiry(self):
        approval=self.approval()
        with self.assertRaises(PermissionError):self.guardian.handle(0,{**approval,'fingerprint':'wrong'})
        with self.guardian.db() as db:
            db.execute('UPDATE proposals SET expires=?',(time.time()-1,))
        with self.assertRaises(PermissionError):self.guardian.handle(0,approval)
        self.writer.assert_not_called()

    def test_stop_and_uncertain_write_never_replayed(self):
        approval=self.approval()
        self.writer.side_effect=OSError('synthetic failure')
        with self.assertRaises(OSError):self.guardian.handle(0,approval)
        with self.assertRaises(PermissionError):self.guardian.handle(0,approval)
        (self.guardian.state/'STOP').touch()
        with self.assertRaises(PermissionError):self.guardian.handle(1000,self.request)
        self.writer.assert_called_once()

    def test_identity_changes_and_arguments_cannot_reuse_approval(self):
        approval=self.approval()
        with self.assertRaises(PermissionError):self.guardian.handle(999,self.request)
        changed={**EventValidationTests.event,'title':'different'}
        with self.assertRaises(ValueError):self.guardian.handle(1000,{**self.request,'content':json.dumps(changed)})
        with self.assertRaises(PermissionError):self.guardian.handle(0,{**approval,'agent':'other'})
        self.writer.assert_not_called()
