"""Persistent owner-selected inference route with a closed mode set."""
import json
import os
from pathlib import Path


MODES = frozenset({'auto', 'gpu', 'cpu'})
DEFAULT_PATH = Path('/var/lib/karen/owner-compute-mode/compute-mode.json')


class ComputeModeStore:
    def __init__(self, path=None):
        self.path = Path(path or os.environ.get('KAREN_COMPUTE_MODE_FILE', DEFAULT_PATH))

    def get(self):
        try:
            value = json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return 'auto'
        if not isinstance(value, dict) or set(value) != {'mode'} or value.get('mode') not in MODES:
            return 'auto'
        return value['mode']

    def set(self, mode):
        if not isinstance(mode, str) or mode not in MODES:
            raise ValueError('invalid_compute_mode')
        if not self.path.parent.is_dir():
            raise OSError('compute_mode_directory_unavailable')
        temporary = self.path.with_name(self.path.name + '.tmp')
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
        try:
            with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
                json.dump({'mode': mode}, stream, separators=(',', ':'))
                stream.write('\n')
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(temporary, 0o640)
            os.replace(temporary, self.path)
        finally:
            temporary.unlink(missing_ok=True)
        return mode
