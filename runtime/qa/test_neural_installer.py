import base64
from contextlib import ExitStack
import hashlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock

SPEC = importlib.util.spec_from_file_location('neural_installer',
    Path(__file__).resolve().parents[1] / 'deploy/server/install_inference.py')
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


class NeuralInstallerTests(unittest.TestCase):
    def fixture(self, root, stack):
        names = ['server_inference_proxy.py', 'server_neural_events.py', 'server_neural.py',
                 'neural_web/index.html', 'neural_web/app.js', 'neural_web/style.css', 'karen-neural.service']
        content = b'# reviewed source\n'
        bundle = {name: {'data': base64.b64encode(content).decode(),
                         'sha256': hashlib.sha256(content).hexdigest()} for name in names}
        original_path = Path
        def paths(value):
            return root / str(value).lstrip('/') if str(value).startswith('/') else original_path(value)
        proxy = paths('/opt/karen-tools/server_inference_proxy.py')
        proxy.parent.mkdir(parents=True)
        proxy.write_bytes(content)
        stack.enter_context(patch.object(installer, 'Path', side_effect=paths))
        stack.enter_context(patch.object(installer.os, 'geteuid', return_value=0, create=True))
        stack.enter_context(patch.object(installer.os, 'chown', create=True))
        stack.enter_context(patch.object(installer.subprocess, 'check_output', return_value='192.168.100.41\n'))
        stack.enter_context(patch.object(installer, 'BACKUP_ROOT', root / 'backups'))
        stack.enter_context(patch.object(installer, 'require_idle'))
        stack.enter_context(patch.object(installer, 'wait_ready'))
        stack.enter_context(patch('socket.socket', return_value=MagicMock()))
        run = stack.enter_context(patch.object(installer, 'run'))
        opener = MagicMock()
        opener.open.side_effect = lambda *a, **kw: io.BytesIO(b'{"backend":"connected"}')
        stack.enter_context(patch.object(installer.urllib.request, 'build_opener', return_value=opener))
        paths('/etc').mkdir()
        return bundle, paths, run

    def test_review_is_read_only_and_reapply_does_not_restart_inference(self):
        with tempfile.TemporaryDirectory() as temporary, ExitStack() as stack:
            bundle, paths, run = self.fixture(Path(temporary), stack)
            self.assertFalse(installer.install_neural(bundle, '192.168.100.41')['applied'])
            run.assert_not_called()
            self.assertFalse(paths('/etc/karen-neural.env').exists())
            for _ in range(2):
                self.assertTrue(installer.install_neural(bundle, '192.168.100.41', True)['applied'])
            installer.require_idle.assert_not_called()
            calls = [call.args for call in run.call_args_list]
            self.assertNotIn(('systemctl', 'restart', 'karen-inference'), calls)
            self.assertNotIn(('systemctl', 'restart', 'ollama'), calls)
            self.assertNotIn(('systemctl', 'restart', 'karen-assistant'), calls)
            self.assertEqual(paths('/opt/karen-tools/neural_web/app.js').read_bytes(), b'# reviewed source\n')

    def test_failure_restores_files_without_interrupting_unrestarted_proxy(self):
        with tempfile.TemporaryDirectory() as temporary, ExitStack() as stack:
            bundle, paths, run = self.fixture(Path(temporary), stack)
            stack.enter_context(patch.object(installer, 'wait_ready', side_effect=RuntimeError('not ready')))
            with self.assertRaisesRegex(RuntimeError, 'not ready'):
                installer.install_neural(bundle, '192.168.100.41', True)
            self.assertEqual(paths('/opt/karen-tools/server_inference_proxy.py').read_bytes(), b'# reviewed source\n')
            self.assertFalse(paths('/etc/karen-neural.env').exists())
            self.assertFalse(paths('/opt/karen-tools/server_neural.py').exists())
            self.assertNotIn(('systemctl', 'restart', 'karen-inference'), [call.args for call in run.call_args_list])

    def test_unknown_source_and_tampered_bundle_are_rejected_before_mutation(self):
        with tempfile.TemporaryDirectory() as temporary, ExitStack() as stack:
            bundle, paths, run = self.fixture(Path(temporary), stack)
            bundle['server_neural.py']['sha256'] = '0' * 64
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                installer.install_neural(bundle, '192.168.100.41', True)
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
