from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from karen_server_status import UNITS, cron_status, resident_status, services, storage_status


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

    def test_current_cron_schedule_and_invalid_row_are_isolated(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'status.sqlite'
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('CREATE TABLE cron_jobs(name,enabled,state_json,job_json)')
                db.executemany('INSERT INTO cron_jobs VALUES (?,?,?,?)', [
                    ('karen-morning-briefing', 1, '{"lastRunStatus":"ok"}',
                     json.dumps({'schedule': {'kind': 'cron', 'expr': '0 7 * * *',
                                              'tz': 'America/Santo_Domingo'},
                                 'payload': 'PRIVATE DATA'})),
                    ('karen-night-briefing', 1, 'PRIVATE DATA', json.dumps({
                        'schedule': {'kind': 'cron', 'expr': 'PRIVATE DATA',
                                     'tz': 'America/Santo_Domingo'}})),
                    ('unknown-job', 1, '{}', '{}'),
                ])
            with patch('karen_server_status.ZoneInfo') as zoneinfo:
                jobs = cron_status(path)['jobs']
            zoneinfo.assert_called_once_with('America/Santo_Domingo')
            self.assertEqual(jobs['karen-morning-briefing']['schedule'], {
                'expression': '0 7 * * *', 'timezone': 'America/Santo_Domingo'})
            self.assertEqual(jobs['karen-morning-briefing']['last_run'], 'ok')
            self.assertIsNone(jobs['karen-night-briefing']['schedule'])
            self.assertIsNone(jobs['karen-night-briefing']['last_run'])
            self.assertNotIn('PRIVATE DATA', str(jobs))
            self.assertNotIn('unknown-job', jobs)

    def test_storage_probe_uses_parent_without_creating_database(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'missing.sqlite'
            result = storage_status(path)
            self.assertTrue(result['available'])
            self.assertGreater(result['total_bytes'], 0)
            self.assertGreaterEqual(result['free_bytes'], 0)
            self.assertFalse(path.exists())
            self.assertEqual(storage_status(path / 'nested.sqlite'), {'available': False})

    def test_services_batches_units_and_handles_unusable_output(self):
        values = ['active', 'inactive', 'unexpected', *(['failed'] * (len(UNITS) - 3))]
        output = subprocess.CompletedProcess([], 3, stdout='\n'.join(values))
        with patch('karen_server_status.subprocess.run', return_value=output) as run:
            statuses = services()
        run.assert_called_once_with(['systemctl', 'is-active', *UNITS], capture_output=True,
                                    text=True, timeout=2, check=False)
        self.assertEqual(list(statuses.values())[:4], ['active', 'inactive', None, 'failed'])
        output.stdout = 'active'
        with patch('karen_server_status.subprocess.run', return_value=output):
            self.assertEqual(services(), dict.fromkeys(UNITS))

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
