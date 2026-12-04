"""Installer plan/rollback checks with a simulated gateway and temporary files."""
import base64
import hashlib
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('daily_installer',
    Path(__file__).resolve().parents[1] / 'deploy/server/install_daily.py')
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


class InstallerTests(unittest.TestCase):
    def test_review_checks_hashes_without_writes_or_gateway_calls(self):
        bundle = {name: {'data': base64.b64encode(b'# harmless\n').decode(),
                         'sha256': hashlib.sha256(b'# harmless\n').hexdigest()}
                  for name in installer.FILES}
        morning = {'id': 'fixture', 'name': 'karen-morning-briefing',
                   'schedule': {'expr': '15 6 * * *'},
                   'delivery': {'mode': 'announce', 'channel': 'whatsapp', 'to': 'fixture'}}
        with patch.object(installer.os, 'geteuid', create=True, return_value=0), \
                patch.object(installer, 'jobs', return_value=[morning]), \
                patch.object(installer.subprocess, 'run') as run, \
                patch.object(installer, 'cli') as cli:
            run.return_value.returncode = 0
            result = installer.install(bundle)
        self.assertFalse(result['applied'])
        self.assertEqual(result['morning_preserved'], '06:15')
        cli.assert_not_called()

    def test_bad_hash_fails_before_accessing_gateway_or_backups(self):
        bundle = {name: {'data': base64.b64encode(b'# harmless\n').decode(), 'sha256': 'bad'}
                  for name in installer.FILES}
        with patch.object(installer.os, 'geteuid', create=True, return_value=0), \
                patch.object(installer, 'jobs') as jobs:
            with self.assertRaises(ValueError):
                installer.install(bundle, apply=True)
        jobs.assert_not_called()

    def test_gateway_failure_never_prints_private_response(self):
        with patch.object(installer.subprocess, 'run') as run:
            run.return_value.returncode = 1
            run.return_value.stdout = 'private-recipient'
            run.return_value.stderr = 'private-configuration'
            with self.assertRaises(RuntimeError) as error:
                installer.cli('edit', 'fixture')
        self.assertNotIn('private', str(error.exception))


if __name__ == '__main__':
    unittest.main()
