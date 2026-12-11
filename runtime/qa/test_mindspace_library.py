"""Temporary catalogue data only. No vault, production model or live server writes."""
import hashlib
from contextlib import closing
import json
import sqlite3
from pathlib import Path
import tempfile
import unittest

from karen_core2.obsidian import ObsidianManager
from mindspace.library import LibraryCatalog, ObsidianIndex
from mindspace.core import Core, GuardianClient, serve
from qa.test_mindspace import running, http


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.vault = self.root / 'vault'
        (self.vault / 'Allowed').mkdir(parents=True)
        (self.vault / 'Other').mkdir()
        for i in range(24):
            (self.vault / 'Allowed' / f'Note-{i:02}.md').write_text('Synthetic catalogue content ' + str(i))
        (self.vault / 'Other' / 'Hidden.md').write_text('Private fixture never returned')
        self.index = self.root / 'index.sqlite'
        manager = ObsidianManager(self.vault, ['Allowed'], self.index)
        manager.reindex()
        manager.close()
        self.config = self.root / 'obsidian.json'
        self.config.write_text(json.dumps({'vault': str(self.vault), 'scopes': ['Allowed']}))
        self.catalog = LibraryCatalog(obsidian=ObsidianIndex(self.config, self.index))

    def test_read_only_scope_pagination_and_preview_only_on_demand(self):
        before = hashlib.sha256(self.index.read_bytes()).hexdigest()
        first = self.catalog.search('obsidian')
        self.assertEqual(first['state'], 'connected')
        self.assertEqual(len(first['items']), 20)
        self.assertEqual(first['next'], 20)
        self.assertNotIn('text', first['items'][0])
        self.assertNotIn('body', first['items'][0])
        self.assertTrue(all(i['path'].startswith('Allowed/') for i in first['items']))
        self.assertTrue(all('Obsidian' in i['provenance'] for i in first['items']))
        self.assertEqual(len(self.catalog.search('obsidian', '', 20)['items']), 4)
        self.assertIn('Synthetic', self.catalog.preview('obsidian', first['items'][0]['id'])['text'])
        self.assertEqual(before, hashlib.sha256(self.index.read_bytes()).hexdigest())

    def test_unauthorized_paths_and_sql_are_not_queries_or_previews(self):
        # Old/hostile index rows cannot grant scope or bypass path validation.
        with closing(sqlite3.connect(self.index)) as db:
            db.executemany('INSERT INTO obsidian_notes(path,hash,body) VALUES(?,?,?)', [
                ('Other/Hidden.md', 'fixture', 'InjectedBad'),
                ('Allowed/../Other/Hidden.md', 'fixture', 'InjectedBad'),
                ('Allowed/.hidden.md', 'fixture', 'InjectedBad')])
            db.commit()
        self.assertEqual(self.catalog.search('obsidian', 'InjectedBad')['items'], [])
        for path in ['Other/Hidden.md', '../Other/Hidden.md', '/etc/passwd', 'Allowed/../Other/Hidden.md']:
            with self.assertRaises((ValueError, PermissionError)):
                self.catalog.preview('obsidian', path)
        self.assertEqual(self.catalog.search('obsidian', "' OR 1=1 --")['items'], [])
        with self.assertRaises(ValueError):
            self.catalog.search('obsidian', '', -1)

    def test_original_configuration_revocation_fails_closed(self):
        self.config.write_text(json.dumps({'vault': str(self.vault), 'scopes': ['Other']}))
        self.assertEqual(self.catalog.search('obsidian')['state'], 'denied')
        with self.assertRaises(PermissionError):
            self.catalog.preview('obsidian', 'Allowed/Note-00.md')

    def test_absent_sources_are_not_connected_and_no_archive_is_invented(self):
        for source in ['archive', 'obsidian']:
            result = LibraryCatalog().search(source)
            self.assertEqual(result['state'], 'not_connected')
            self.assertEqual(result['items'], [])
        self.assertEqual(self.catalog.search('archive')['items'], [])

    def test_authenticated_http_pagination_and_denial(self):
        core = Core(self.root / 'world.sqlite', GuardianClient('i' * 40, 1), library=self.catalog)
        try:
            with running(serve(core, 'o' * 40, 0)) as server:
                path = '/api/library?source=obsidian&q=&offset=0'
                self.assertEqual(http(server, path, 'wrong')[0], 401)
                status, result, _ = http(server, path, 'o' * 40)
                self.assertEqual(status, 200)
                self.assertEqual(len(json.loads(result)['items']), 20)
                self.assertEqual(http(server, path + '&sql=select', 'o' * 40)[0], 400)
                self.assertEqual(http(server, '/api/library/preview?source=obsidian&id=Other%2FHidden.md', 'o' * 40)[0], 403)
                self.assertEqual(http(server, '/api/library/preview?source=obsidian&id=Allowed%2FNote-00.md', 'o' * 40)[0], 200)
        finally:
            core.close()


if __name__ == '__main__':
    unittest.main()
