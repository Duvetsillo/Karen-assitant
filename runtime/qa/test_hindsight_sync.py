"""Synthetic vault and bank only. Never accesses a real vault, service or model."""
from http.server import ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import quote, unquote
from urllib.request import Request, urlopen

from hindsight_memory.bulk_protocol import document_item
from hindsight_memory.gateway import Handler
from hindsight_memory.semantic import SemanticNotes
from hindsight_memory.sync import Sync
from qa.test_mindspace import running
from server_knowledge import VaultIndex


class Bank:
    """Reproduces the upstream rule: a known operation is not executed again."""

    def __init__(self):
        self.documents, self.operations, self.log, self.fail = {}, {}, [], None

    def request(self, path, body=None, method=None):
        kind, _, value = path.removeprefix('/migration/obsidian/').partition('/')
        self.log.append(method or ('POST' if body else 'GET'))
        if self.fail and kind == self.fail:
            raise OSError('synthetic outage')
        if kind == 'retain':
            item, operation = document_item(body)
            if operation not in self.operations:
                self.operations[operation] = item['document_id']
                self.documents[item['document_id']] = item['content']
            return {}
        if kind == 'operations':
            return {'status': 'completed'}
        identifier = unquote(value)
        if method == 'DELETE':
            self.documents.pop(identifier, None)
            self.operations = {k: v for k, v in self.operations.items() if v != identifier}
            return {}
        return {'original_text': self.documents[identifier]}


class SyncTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.vault, self.state = self.root / 'vault', self.root / 'state'
        self.vault.mkdir(); self.state.mkdir()
        self.bank = Bank()

    def note(self, name, text):
        path = self.vault / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8', newline='')
        return path

    def run_sync(self, **options):
        return Sync(self.state, self.vault).run(self.bank, poll=0, **options)

    def stored(self):
        return sorted(self.bank.documents.values())

    def test_bank_follows_new_changed_reverted_and_deleted_notes(self):
        note = self.note('Red.md', 'Versión A')
        self.note('Otra.md', 'Otra nota')
        self.assertEqual(self.run_sync()['uploaded'], 2)
        calls = len(self.bank.log)
        self.assertEqual(self.run_sync()['uploaded'], 0)
        self.assertEqual(len(self.bank.log), calls)
        for text in ('Versión B', 'Versión A'):
            self.note('Red.md', text)
            result = self.run_sync()
            self.assertEqual((result['uploaded'], result['removed']), (1, 1))
            self.assertEqual(self.stored(), ['Otra nota', text])
        note.unlink()
        self.assertEqual(self.run_sync()['removed'], 1)
        self.assertEqual(self.stored(), ['Otra nota'])

    def test_a_note_that_becomes_sensitive_leaves_the_bank(self):
        self.note('Router.md', 'Acceso al router.')
        self.note('.obsidian/oculta.md', 'Oculta')
        self.note('Claves/wifi.md', 'Red')
        self.note('Fija.md', 'Fija')
        self.run_sync()
        self.assertEqual(self.stored(), ['Acceso al router.', 'Fija'])
        self.note('Router.md', 'password: valor-sintetico')
        result = self.run_sync()
        self.assertEqual((self.stored(), result['skipped']), (['Fija'], {'sensitive': 1}))

    def test_mass_disappearance_halts_and_deletes_nothing(self):
        for number in range(40):
            self.note(f'{number}.md', f'Nota {number}')
        self.run_sync()
        for number in range(30):
            (self.vault / f'{number}.md').unlink()
        self.assertEqual(self.run_sync()['halted'], 'too_many_missing_notes')
        self.assertEqual(len(self.bank.documents), 40)
        self.assertEqual(self.run_sync(allow_removals=True)['removed'], 30)

    def test_outage_keeps_the_previous_version_and_the_next_round_recovers(self):
        self.note('Red.md', 'Versión A')
        self.run_sync()
        self.note('Red.md', 'Versión B')
        for stage in ('retain', 'operations'):
            self.bank.fail = stage
            with self.assertRaises(OSError):
                self.run_sync()
            self.assertIn('Versión A', self.stored())
        self.bank.fail = None
        self.run_sync()
        self.assertEqual(self.stored(), ['Versión B'])

    def test_gateway_lets_only_the_synchronizer_delete(self):
        keys = {name: name[0] * 40 for name in ('karen', 'admin')}
        keys.update({'obsidian-importer': 'i' * 40, 'obsidian-sync': 's' * 40})
        calls = []

        def upstream(_handler, path, body=None, method=None):
            calls.append((method, path))
            return {}
        identifier = 'obsidian/Red.md@' + 'a' * 64
        with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
            server.keys, server.upstream_key, server.importer_expires = keys, 'u' * 40, time.time() + 60
            with running(server), patch('hindsight_memory.bulk_gateway.upstream', upstream), patch('builtins.print'):
                def delete(key, target):
                    request = Request(f'http://127.0.0.1:{server.server_port}{target}', method='DELETE',
                                      headers={'Authorization': 'Bearer ' + key})
                    try:
                        with urlopen(request, timeout=5) as response:
                            return response.status
                    except HTTPError as error:
                        error.close()
                        return error.code
                target = '/migration/obsidian/documents/' + quote(identifier, safe='')
                self.assertEqual([delete(keys[n], target) for n in ('karen', 'admin', 'obsidian-importer')], [403] * 3)
                self.assertEqual(delete('x' * 40, target), 401)
                self.assertEqual(delete(keys['obsidian-sync'], '/memory/karen'), 404)
                self.assertEqual(delete(keys['obsidian-sync'], '/migration/obsidian/documents/otro'), 400)
                self.assertEqual(calls, [])
                self.assertEqual(delete(keys['obsidian-sync'], target), 200)
        self.assertEqual([method for method, _ in calls], ['DELETE', 'DELETE'])
        self.assertTrue(calls[1][1].startswith('operations/') and calls[1][1].endswith('/delete'))


class SemanticTests(unittest.TestCase):
    def test_only_current_and_similar_notes_are_combined(self):
        body = 'El bloqueo de publicidad funciona en el nodo de servicios de la casa.'

        class Semantic:
            queries = []

            def recall(self, query):
                self.queries.append(query)
                return self.rows
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'vault').mkdir()
            (root / 'vault/Red.md').write_text(body, encoding='utf-8')
            semantic = Semantic()
            index = VaultIndex(root / 'vault', root / 'index.db', None, semantic)
            index.refresh()
            digest = index.connect()
            value = digest.execute('SELECT digest FROM notes').fetchone()[0]
            digest.close()
            row = {'path': 'Red.md', 'digest': value, 'body': body, 'score': .6}
            semantic.rows = [row]
            self.assertIn('Nota: Red.md', index.context_for('¿cómo quito los anuncios?')[0])
            for change in ({'digest': 'viejo'}, {'score': .44}, {'path': 'Borrada.md'}):
                semantic.rows = [{**row, **change}]
                self.assertEqual(index.context_for('¿cómo quito los anuncios?'), ('', 0))
            semantic.queries.clear()
            index.context_for('hola karen, ¿todo bien?')
            self.assertEqual(semantic.queries, [])

    def test_outage_returns_nothing_and_pauses_requests(self):
        notes = SemanticNotes.__new__(SemanticNotes)
        notes.retry_at, notes.cooldown, notes.slot, calls = 0, 60, threading.Lock(), []

        def fetch(query):
            calls.append(query)
            raise TimeoutError
        notes.fetch = fetch
        self.assertEqual([notes.recall('red'), notes.recall('red')], [[], []])
        self.assertEqual(len(calls), 1)

    def test_queries_with_credentials_are_not_sent(self):
        notes = SemanticNotes.__new__(SemanticNotes)
        notes.retry_at, notes.slot = 0, threading.Lock()
        notes.fetch = lambda query: self.fail('sent')
        self.assertEqual(notes.recall('password: valor-sintetico'), [])


if __name__ == '__main__':
    unittest.main()
