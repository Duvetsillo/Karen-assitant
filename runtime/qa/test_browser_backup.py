import importlib.util
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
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
                manifest = json.loads((target / 'manifest.json').read_text())
                self.assertTrue(manifest['restore_requires_stop'])
                self.assertFalse(manifest['cross_database_atomic'])

                db.execute("UPDATE source SET id = 'changed after backup'")
                db.commit()
                restored = root / 'restored'
                for name, digest in manifest['files'].items():
                    source = target / name
                    destination = restored / name
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, destination)
                    self.assertEqual(hashlib.sha256(destination.read_bytes()).hexdigest(), digest)

                with closing(sqlite3.connect(restored / 'browser-data/digital.sqlite')) as recovered:
                    self.assertEqual(recovered.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
                    self.assertEqual(recovered.execute('SELECT id FROM source').fetchone()[0], 'fixture')
                self.assertTrue((restored / 'browser-control/STOP').is_file())
                self.assertEqual(json.loads((restored / 'browser-policy.json').read_text()), {'devices': {}})
                self.assertEqual(db.execute('SELECT id FROM source').fetchone()[0], 'changed after backup')
                with self.assertRaises(FileExistsError):
                    module.snapshot(root, target)
