"""Preview and rollback use temporary files and a simulated native scheduler."""
import base64
from copy import deepcopy
from contextlib import closing
import hashlib
import importlib.util
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch
from contextlib import ExitStack
import json

spec = importlib.util.spec_from_file_location('proactive_installer',
    Path(__file__).resolve().parents[1] / 'deploy/server/install_proactive.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class ProactiveInstallerTests(unittest.TestCase):
    def test_contextual_revision_preserves_existing_private_profile(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root, bundle, entry = self.contextual_fixture(directory, stack)
            installer.update_contextual(bundle, entry, apply=True)
            baseline = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in bundle}
            profile_before = (root / 'profile.json').read_bytes()
            raw = b'# next contextual revision\n'
            for item in bundle.values():
                item.update(data=base64.b64encode(raw).decode(), sha256=hashlib.sha256(raw).hexdigest())
            real_write = installer.atomic_write
            with patch.object(installer, 'CONTEXTUAL_V1', baseline), patch.object(installer, 'atomic_write', wraps=real_write) as write:
                self.assertTrue(installer.update_contextual(bundle, entry, apply=True)['applied'])
                self.assertFalse(any(call.args[0] == installer.PROFILE for call in write.call_args_list))
            self.assertEqual((root / 'profile.json').read_bytes(), profile_before)

    def contextual_fixture(self, directory, stack):
        root = Path(directory)
        original = b'# reviewed baseline\n'
        names = ['server_daily.py', 'server_assistant.py', 'server_mail_alerts.py']
        for name in names:
            (root / name).write_bytes(original)
        db = root / 'state.sqlite'
        with closing(sqlite3.connect(db)) as connection:
            connection.execute('CREATE TABLE cron_run_receipts (status TEXT)')
        jobs = [{'name': 'karen-' + slot + '-briefing'} for slot in ('morning', 'midday', 'afternoon', 'night')]
        jobs.append({'name': installer.NAME})
        for attribute, value in [('ROOT', root), ('PROFILE', root / 'profile.json'), ('DB', db),
                                 ('BACKUPS', root / 'backups'), ('CONTEXTUAL_BASELINE',
                                  {name: hashlib.sha256(original).hexdigest() for name in names})]:
            stack.enter_context(patch.object(installer, attribute, value))
        stack.enter_context(patch.object(installer.os, 'geteuid', create=True, return_value=0))
        stack.enter_context(patch.object(installer.os, 'chown', create=True))
        stack.enter_context(patch.object(installer, 'service_gid', return_value=0))
        stack.enter_context(patch.object(installer, 'jobs', return_value=jobs))
        raw = b'# contextual revision\n'
        bundle = {name: {'data': base64.b64encode(raw).decode(), 'sha256': hashlib.sha256(raw).hexdigest()}
                  for name in [*names, 'contextual_intelligence.py']}
        profile = json.dumps({'timezone': 'America/Santo_Domingo', 'places': []}).encode()
        entry = {'data': base64.b64encode(profile).decode(), 'sha256': hashlib.sha256(profile).hexdigest()}
        return root, bundle, entry

    def test_contextual_preview_is_read_only_and_rejects_drift(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root, bundle, entry = self.contextual_fixture(directory, stack)
            before = {p.name: p.read_bytes() for p in root.iterdir()}
            self.assertFalse(installer.update_contextual(bundle, entry)['applied'])
            self.assertEqual(before, {p.name: p.read_bytes() for p in root.iterdir()})
            (root / 'server_daily.py').write_bytes(b'# unreviewed edit\n')
            with self.assertRaises(ValueError):
                installer.update_contextual(bundle, entry, apply=True)
            self.assertFalse((root / 'backups').exists())

    def test_contextual_install_preserves_cron_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root, bundle, entry = self.contextual_fixture(directory, stack)
            with patch.object(installer, 'cli') as cli:
                result = installer.update_contextual(bundle, entry, apply=True)
                self.assertTrue(result['applied'])
                self.assertTrue((root / 'profile.json').exists())
                self.assertTrue(installer.update_contextual(bundle, entry, apply=True)['already_installed'])
                cli.assert_not_called()

    def test_contextual_failure_restores_sources_and_removes_new_files(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root, bundle, entry = self.contextual_fixture(directory, stack)
            original = (root / 'server_daily.py').read_bytes()
            real_write = installer.atomic_write
            def fail_profile(path, *args, **kwargs):
                if path == installer.PROFILE:
                    raise OSError('synthetic write failure')
                return real_write(path, *args, **kwargs)
            with patch.object(installer, 'atomic_write', side_effect=fail_profile):
                with self.assertRaises(OSError):
                    installer.update_contextual(bundle, entry, apply=True)
            for name in installer.CONTEXTUAL_BASELINE:
                self.assertEqual((root / name).read_bytes(), original)
            self.assertFalse((root / 'contextual_intelligence.py').exists())
            self.assertFalse((root / 'profile.json').exists())

    def test_contextual_rejects_running_jobs_and_corrupted_bundle(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root, bundle, entry = self.contextual_fixture(directory, stack)
            with closing(sqlite3.connect(installer.DB)) as connection:
                connection.execute("INSERT INTO cron_run_receipts VALUES ('running')")
                connection.commit()
            with self.assertRaises(ValueError):
                installer.update_contextual(bundle, entry, apply=True)
            self.assertFalse((root / 'backups').exists())
            bundle['server_daily.py']['sha256'] = 'invalid'
            with self.assertRaises(ValueError):
                installer.update_contextual(bundle, entry)

    def test_atomic_write_preserves_existing_staging_file(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'source.py'
            staging = target.with_name('source.py.contextual-new')
            staging.write_bytes(b'preserve interrupted work')
            with self.assertRaises(FileExistsError):
                installer.atomic_write(target, b'new', 0o644)
            self.assertEqual(staging.read_bytes(), b'preserve interrupted work')

    def test_preview_never_writes_and_rejects_unreviewed_server_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = b'# reviewed fixture\n'
            names = ['server_daily.py', 'server_assistant.py', 'server_mail_alerts.py', 'contextual_intelligence.py']
            for name in names[:2]:
                (root / name).write_bytes(raw)
            bundle = {name: {'data': base64.b64encode(raw).decode(),
                             'sha256': hashlib.sha256(raw).hexdigest()} for name in names}
            morning = {'id': 'morning', 'name': 'karen-morning-briefing',
                       'delivery': {'mode': 'announce', 'channel': 'whatsapp', 'to': 'fixture'}}
            expected = {name: hashlib.sha256(raw).hexdigest() for name in names[:2]}
            with patch.object(installer, 'ROOT', root), patch.object(installer, 'EXPECTED', expected), \
                    patch.object(installer.os, 'geteuid', create=True, return_value=0), \
                    patch.object(installer, 'jobs', return_value=[morning]), patch.object(installer, 'cli') as cli:
                result = installer.install(bundle)
                self.assertFalse(result['applied'])
                self.assertEqual(len(list(root.iterdir())), 2)
                cli.assert_not_called()
                (root / names[0]).write_bytes(b'# unrelated manual change\n')
                with self.assertRaises(ValueError):
                    installer.install(bundle, apply=True)
                cli.assert_not_called()

    def test_enable_failure_restores_sources_and_disables_only_new_job(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            db = root / 'existing.sqlite'
            with closing(sqlite3.connect(db)) as connection:
                connection.execute('CREATE TABLE cron_run_receipts (status TEXT)')
            raw = b'# original fixture\n'
            names = ['server_daily.py', 'server_assistant.py', 'server_mail_alerts.py', 'contextual_intelligence.py']
            for name in names[:2]:
                (root / name).write_bytes(raw)
            updated = b'# updated fixture\n'
            bundle = {name: {'data': base64.b64encode(updated).decode(),
                             'sha256': hashlib.sha256(updated).hexdigest()} for name in names}
            morning = {'id': 'morning', 'name': 'karen-morning-briefing',
                       'delivery': {'mode': 'announce', 'channel': 'whatsapp', 'to': 'fixture'}}
            def invoke(*args):
                if args[0] == 'add':
                    return {'id': 'new-alert'}
                if args[0] == 'enable':
                    raise RuntimeError('synthetic scheduler failure')
                return {}
            with patch.object(installer, 'ROOT', root), patch.object(installer, 'DB', db), \
                    patch.object(installer, 'BACKUPS', root / 'backups'), \
                    patch.object(installer, 'EXPECTED', {name: hashlib.sha256(raw).hexdigest() for name in names[:2]}), \
                    patch.object(installer.os, 'geteuid', create=True, return_value=0), \
                    patch.object(installer, 'jobs', return_value=[deepcopy(morning)]), \
                    patch.object(installer, 'cli', side_effect=invoke) as cli, \
                    patch.dict('sys.modules', {'server_mail_alerts': Mock()}):
                with self.assertRaises(RuntimeError):
                    installer.install(bundle, apply=True)
                cli.assert_any_call('disable', 'new-alert')
            for name in names[:2]:
                self.assertEqual((root / name).read_bytes(), raw)
            self.assertFalse((root / names[2]).exists())
            self.assertFalse((root / names[3]).exists())


if __name__ == '__main__':
    unittest.main()
