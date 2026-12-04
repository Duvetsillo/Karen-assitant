import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('inference_installer',
    Path(__file__).resolve().parents[1] / 'deploy/server/install_inference.py')
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


class InstallerTests(unittest.TestCase):
    def bundle(self):
        return {name: {'data': base64.b64encode(b'# fixture\n').decode(),
                       'sha256': hashlib.sha256(b'# fixture\n').hexdigest()}
                for name in installer.FILES}

    def test_plan_and_hash_check_never_mutate(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            config = directory / 'config.json'
            config.write_text(json.dumps({'models': {'providers': {'ollama': {
                'baseUrl': 'http://127.0.0.1:11434', 'apiKey': 'fixture'}}}}))
            before = config.read_bytes()
            files = {name: directory / name for name in installer.FILES}
            with patch.object(installer.os, 'geteuid', return_value=0, create=True), \
                    patch.object(installer, 'CONFIG', config), patch.object(installer, 'FILES', files), \
                    patch.object(installer, 'ENVIRONMENT', directory / 'env'), \
                    patch.object(installer, 'atomic') as write, patch.object(installer, 'run') as run:
                report = installer.install(self.bundle())
                self.assertFalse(report['applied'])
                self.assertNotIn('fixture', json.dumps(report))
                self.assertEqual(config.read_bytes(), before)
                write.assert_not_called()
                run.assert_not_called()
                bundle = self.bundle()
                next(iter(bundle.values()))['sha256'] = '0' * 64
                with self.assertRaises(ValueError):
                    installer.install(bundle, apply=True)
                write.assert_not_called()

    def test_activation_requires_apply(self):
        with patch.object(installer.os, 'geteuid', return_value=0, create=True):
            with self.assertRaises(ValueError):
                installer.install(self.bundle(), activate=True)

    def test_rollback_restores_exact_bytes_and_rejects_concurrent_edit(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            backup = root / 'inference-fixture'
            backup.mkdir()
            (backup / 'openclaw-before.json').write_bytes(b'{"old":true}\n')
            active = b'{"new":true}\n'
            (backup / 'active-config.sha256').write_text(hashlib.sha256(active).hexdigest())
            config = root / 'config.json'
            config.write_bytes(b'{"concurrent":true}')
            with patch.object(installer.os, 'geteuid', return_value=0, create=True), \
                    patch.object(installer.os, 'chown', create=True), \
                    patch.object(installer, 'BACKUP_ROOT', root), \
                    patch.object(installer, 'CONFIG', config), patch.object(installer, 'run') as run:
                with self.assertRaises(ValueError):
                    installer.rollback(backup)
                run.assert_not_called()
                config.write_bytes(active)
                self.assertTrue(installer.rollback(backup)['restored'])
                self.assertEqual(config.read_bytes(), b'{"old":true}\n')
                run.assert_called_once_with('systemctl', 'disable', '--now', 'karen-inference.service')

    def test_rollback_rejects_outside_path_before_reading_or_stopping(self):
        with patch.object(installer.os, 'geteuid', return_value=0, create=True), \
                patch.object(installer, 'run') as run:
            with self.assertRaises(ValueError):
                installer.rollback('/tmp/arbitrary')
            run.assert_not_called()

    def test_upgrade_review_never_restarts_or_exports_existing_secret(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            files = {name: root / name for name in installer.PREVIOUS_MODULES}
            for path in files.values():
                path.write_bytes(b'# installed fixture\n')
            expected = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in files.items()}
            environment = root / 'environment'
            environment.write_text('KAREN_INFERENCE_TOKEN=synthetic-private-value\nKAREN_FAST_GREETINGS=0\n')
            bundle = {name: {'data': base64.b64encode(b'# upgraded fixture\n').decode(),
                            'sha256': hashlib.sha256(b'# upgraded fixture\n').hexdigest()}
                      for name in files}
            with patch.object(installer.os, 'geteuid', return_value=0, create=True), \
                    patch.object(installer, 'FILES', files), patch.object(installer, 'PREVIOUS_MODULES', expected), \
                    patch.object(installer, 'ENVIRONMENT', environment), \
                    patch.object(installer, 'RESIDENCY_OVERRIDE', root / 'residency.conf'), \
                    patch.object(installer, 'ollama_settings', return_value={
                        'OLLAMA_MAX_LOADED_MODELS': '1', 'OLLAMA_NUM_PARALLEL': '1'}), \
                    patch.object(installer, 'atomic') as write, patch.object(installer, 'run') as run:
                report = installer.upgrade(bundle)
                self.assertFalse(report['applied'])
                self.assertEqual(report['restart'], ['ollama', 'karen-inference'])
                self.assertNotIn('synthetic-private-value', json.dumps(report))
                write.assert_not_called();run.assert_not_called()
                files['server_inference.py'].write_text('concurrent edit')
                with self.assertRaises(ValueError):
                    installer.upgrade(bundle, apply=True)
                write.assert_not_called();run.assert_not_called()

    def test_upgrade_rollback_rejects_unrelated_backup(self):
        with patch.object(installer.os, 'geteuid', return_value=0, create=True):
            with self.assertRaises(ValueError):
                installer.rollback_upgrade('/tmp/unrelated')

    def test_maintenance_refuses_active_queue_before_process_inspection(self):
        with patch.object(installer, 'proxy_health', return_value={'busy': True, 'queue_depth': 0}), \
                patch.object(installer.subprocess, 'check_output') as inspect:
            with self.assertRaises(installer.MaintenanceBusy):
                installer.require_idle()
            inspect.assert_not_called()

    def test_failed_upgrade_restores_modules_environment_and_residency(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            files = {name: root / name for name in installer.PREVIOUS_MODULES}
            old = b'# installed\n'
            for path in files.values():
                path.write_bytes(old)
            expected = {name: hashlib.sha256(old).hexdigest() for name in files}
            environment = root / 'environment'
            original_environment = b'KAREN_INFERENCE_TOKEN=fixture\nKAREN_FAST_GREETINGS=0\n'
            environment.write_bytes(original_environment)
            override = root / 'service.d/residency.conf'
            bundle = {name: {'data': base64.b64encode(b'# upgrade\n').decode(),
                            'sha256': hashlib.sha256(b'# upgrade\n').hexdigest()} for name in files}
            with patch.object(installer.os, 'geteuid', return_value=0, create=True), \
                    patch.object(installer.os, 'chown', create=True), \
                    patch.object(installer, 'FILES', files), patch.object(installer, 'PREVIOUS_MODULES', expected), \
                    patch.object(installer, 'ENVIRONMENT', environment), \
                    patch.object(installer, 'BACKUP_ROOT', root), \
                    patch.object(installer, 'RESIDENCY_OVERRIDE', override), \
                    patch.object(installer, 'ollama_settings', side_effect=[{
                        'OLLAMA_MAX_LOADED_MODELS': '1', 'OLLAMA_NUM_PARALLEL': '1'}, {
                        'OLLAMA_MAX_LOADED_MODELS': '2', 'OLLAMA_NUM_PARALLEL': '1'}]), \
                    patch.object(installer, 'require_idle'), \
                    patch.object(installer, 'wait_ready', side_effect=RuntimeError('not ready')), \
                    patch.object(installer, 'run') as run:
                with self.assertRaisesRegex(RuntimeError, 'not ready'):
                    installer.upgrade(bundle, apply=True)
                self.assertTrue(all(p.read_bytes() == old for p in files.values()))
                self.assertEqual(environment.read_bytes(), original_environment)
                self.assertFalse(override.exists())
                self.assertEqual(run.call_count, 6)


if __name__ == '__main__':
    unittest.main()
