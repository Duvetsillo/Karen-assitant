import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / 'deploy/server/prune_bundled_dependencies.py'
SPEC = importlib.util.spec_from_file_location('karen_dependency_policy', SOURCE)
policy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(policy)


class DependencyPolicyTests(unittest.TestCase):
    def prepare(self, root):
        packages = {}
        for name, version in policy.PINNED.items():
            fallback = root / 'node_modules' / name
            fallback.mkdir(parents=True)
            (fallback / 'package.json').write_text(json.dumps({'name': name, 'version': version}))
            bundled = root / policy.BUNDLED / name
            bundled.mkdir(parents=True)
            (bundled / 'package.json').write_text(json.dumps({'name': name, 'version': '0.0.0'}))
            packages[(policy.BUNDLED / name).as_posix()] = {'version': '0.0.0'}
        (root / 'package-lock.json').write_text(json.dumps({'packages': packages}))

    def test_removes_only_duplicates_and_keeps_audited_fallbacks(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.prepare(root)
            self.assertEqual(set(policy.prune(root)), set(policy.PINNED))
            for name, version in policy.PINNED.items():
                self.assertFalse((root / policy.BUNDLED / name).exists())
                actual = json.loads((root / 'node_modules' / name / 'package.json').read_text())
                self.assertEqual(actual['version'], version)
            self.assertEqual(json.loads((root / 'package-lock.json').read_text())['packages'], {})

    def test_wrong_fallback_prevents_any_removal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.prepare(root)
            fallback = root / 'node_modules/ws/package.json'
            fallback.write_text('{"name":"ws","version":"0.0.0"}')
            with self.assertRaises(ValueError):
                policy.prune(root)
            self.assertTrue((root / policy.BUNDLED / 'music-metadata').is_dir())
            self.assertTrue((root / policy.BUNDLED / 'ws').is_dir())
