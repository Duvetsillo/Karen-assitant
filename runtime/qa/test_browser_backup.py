import importlib.util
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

path = Path(__file__).resolve().parents[1] / 'deploy/hindsight/backup_browser.py'
spec = importlib.util.spec_from_file_location('browser_backup', path)
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)


class BrowserBackupTests(unittest.TestCase):
    def test_online_wal_snapshot_includes_committed_data_and_stop_policy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); (root / 'browser-data').mkdir()
            (root / 'browser-control').mkdir(); (root / 'browser-control/STOP').touch()
            (root / 'browser-policy.json').write_text('{"devices":{}}')
            with closing(sqlite3.connect(root / 'browser-data/digital.sqlite')) as db:
                db.execute('PRAGMA journal_mode=WAL')
                db.execute('CREATE TABLE source(id TEXT)'); db.execute("INSERT INTO source VALUES('fixture')"); db.commit()
                target = root / 'snapshot'
                self.assertEqual(module.snapshot(root, target), 3)
                with closing(sqlite3.connect(target / 'browser-data/digital.sqlite')) as recovered:
                    self.assertEqual(recovered.execute('SELECT id FROM source').fetchone()[0], 'fixture')
                self.assertTrue(json.loads((target / 'manifest.json').read_text())['restore_requires_stop'])
                with self.assertRaises(FileExistsError):
                    module.snapshot(root, target)
