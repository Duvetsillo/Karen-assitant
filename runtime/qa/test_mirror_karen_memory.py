"""Synthetic notes in temporary folders. No server or real vault access."""
from datetime import datetime
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'deploy/desktop'))
from mirror_karen_memory import mirror


class MirrorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.target, self.state = Path(temp.name) / 'notas', Path(temp.name) / 'estado'

    def run_mirror(self, notes, day=3):
        return mirror({k: v.encode() for k, v in notes.items()}, self.target, self.state, datetime(2027, 1, day))

    def read(self, name):
        return (self.target / name).read_text(encoding='utf-8')

    def test_new_changed_and_missing_notes(self):
        self.assertEqual(self.run_mirror({'MEMORY.md': 'uno', 'memory/2027-01-02.md': 'día'})['new'],
                         ['MEMORY.md', 'memory/2027-01-02.md'])
        self.assertEqual(self.run_mirror({'MEMORY.md': 'uno'})['unchanged'], 1)
        self.assertEqual(self.run_mirror({'MEMORY.md': 'dos'}, 10)['updated'], ['MEMORY.md'])
        self.assertEqual(self.read('MEMORY.md'), 'dos')
        self.assertEqual(self.read('memory/2027-01-02.md'), 'día')
        self.assertEqual([p.read_text() for p in (self.state / 'versiones').rglob('MEMORY.md')], ['uno'])
        (self.target / 'MEMORY.md').unlink()
        self.assertEqual(self.run_mirror({'MEMORY.md': 'dos'})['new'], ['MEMORY.md'])

    def test_user_edits_are_never_overwritten(self):
        self.run_mirror({'MEMORY.md': 'uno'})
        (self.target / 'MEMORY.md').write_text('mi edición', encoding='utf-8')
        self.assertEqual(self.run_mirror({'MEMORY.md': 'uno'})['unchanged'], 1)
        for text in ('dos', 'tres'):
            self.assertEqual(self.run_mirror({'MEMORY.md': text})['kept_user_edit'], ['MEMORY.md'])
            self.assertEqual(self.read('MEMORY.md'), 'mi edición')
            self.assertEqual(self.read('MEMORY (servidor).md'), text)

    def test_empty_sensitive_and_foreign_paths_are_not_written(self):
        result = self.run_mirror({'memory/vacia.md': ' \n', 'memory/a.md': 'password: valor-sintetico',
                                  '../fuera.md': 'x', 'memory/../../fuera.md': 'x', 'memory/a.exe': 'x'})
        self.assertEqual(len(result['skipped']), 4)
        self.assertEqual(list(self.target.rglob('*')) if self.target.exists() else [], [])


if __name__ == '__main__':
    unittest.main()
