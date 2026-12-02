import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / 'deploy/server/audit_dependencies.py'
spec = importlib.util.spec_from_file_location('server_dependency_audit', SOURCE)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
POLICY = {'rootDependencies': {'ws': '8.23.1', 'music-metadata': '11.16.0'}}
ZERO = {key: 0 for key in ('info', 'low', 'moderate', 'high', 'critical', 'total')}


class DependencyAuditTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for name, version in {'openclaw': '2026.9.5', **POLICY['rootDependencies']}.items():
            package = self.root / 'node_modules' / name / 'package.json'
            package.parent.mkdir(parents=True)
            package.write_text(json.dumps({'name': name, 'version': version}), encoding='utf-8')

    def run_audit(self, result=None):
        def runner(command, **options):
            self.assertEqual(command, ['npm', 'audit', '--omit=dev', '--json', '--no-progress'])
            return result or subprocess.CompletedProcess(command, 0, json.dumps(
                {'metadata': {'vulnerabilities': ZERO}}))
        return audit.check_installation(self.root, 'openclaw', '2026.9.5', POLICY, runner)

    def test_clean_installation_passes(self):
        self.assertTrue(self.run_audit()['ok'])

    def test_reintroduced_bundle_fails_without_removing_it(self):
        stale = self.root / audit.BUNDLED / 'ws'
        stale.mkdir(parents=True)
        self.assertFalse(self.run_audit()['checks']['no_stale_bundles'])
        self.assertTrue(stale.is_dir())

    def test_wrong_root_version_fails_even_when_audit_passes(self):
        package = self.root / 'node_modules/ws/package.json'
        package.write_text(json.dumps({'name': 'ws', 'version': '8.0.0'}), encoding='utf-8')
        self.assertFalse(self.run_audit()['ok'])

    def test_vulnerability_fails_and_reports_only_counts(self):
        counts = {**ZERO, 'high': 1, 'total': 1}
        result = subprocess.CompletedProcess([], 1, json.dumps({
            'metadata': {'vulnerabilities': counts}, 'sensitive': 'not-for-output'}))
        report = self.run_audit(result)
        self.assertFalse(report['ok'])
        self.assertEqual(report['vulnerabilities']['high'], 1)
        self.assertNotIn('not-for-output', json.dumps(report))

    def test_failed_registry_request_does_not_expose_response(self):
        report = self.run_audit(subprocess.CompletedProcess([], 1, 'private-response'))
        self.assertFalse(report['ok'])
        self.assertIsNone(report['vulnerabilities'])
        self.assertNotIn('private-response', json.dumps(report))


if __name__ == '__main__':
    unittest.main()
