from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from karen_server_status import cron_status, resident_status


class ServerStatusTests(unittest.TestCase):
    def test_status_only_and_explicit_missing(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'status.sqlite'
            self.assertEqual(cron_status(path), {'available': False})
            self.assertFalse(path.exists())
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('CREATE TABLE cron_jobs(name,enabled,state_json)')
                db.execute('INSERT INTO cron_jobs VALUES (?,?,?)',
                           ('karen-important-mail-alerts', 1, json.dumps({
                               'lastRunStatus': 'ok', 'lastDeliveryStatus': 'delivered',
                               'consecutiveErrors': 0, 'lastError': 'PRIVATE DATA'})))
            result = cron_status(path)
            self.assertTrue(result['available'])
            self.assertNotIn('PRIVATE DATA', str(result))
            self.assertEqual(result['jobs']['karen-important-mail-alerts']['last_delivery'], 'delivered')

    def test_audit_counts_only_current_resident_chat(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'audit.sqlite'
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('CREATE TABLE audit(agent,action,decision,at,request_id)')
                db.executemany('INSERT INTO audit VALUES (?,?,?,?,?)', [
                    ('aqua','chat.text','complete',5,'hidden-1'),
                    ('rebecca','chat.text','permitted',6,'hidden-2'),
                    ('rebecca','chat.text','complete',1,'old'),
                    ('karen','chat.text','complete',5,'ignored'),
                    ('aqua','other','complete',5,'ignored'),
                ])
            result = resident_status(path, 4)
            self.assertEqual(result['guardian_jobs_since'],
                             {'aqua': {'complete': 1}, 'rebecca': {'permitted': 1}})
            self.assertNotIn('hidden-', str(result))
