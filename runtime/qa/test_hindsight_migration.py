"""Synthetic vault and transport only. Never accesses a real vault or model."""
from contextlib import closing, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from urllib.error import HTTPError
from urllib.parse import unquote
from urllib.request import Request, urlopen
from unittest.mock import patch

from hindsight_memory.bulk_protocol import document_item
from hindsight_memory.gateway import Handler
from hindsight_memory.migration import Migration
from http.server import ThreadingHTTPServer
from qa.test_mindspace import running


class Link:
    def __init__(self):
        self.documents = {}
        self.operations = set()
        self.posts = 0
        self.lose_ack = False
        self.corrupt = False
        self.corrupt_metadata = False

    def request(self, path, body=None):
        if body is not None:
            item, operation = document_item(body)
            self.posts += 1
            self.documents[item['document_id']] = {'original_text': item['content'], 'document_metadata': item['metadata']}
            self.operations.add(operation)
            if self.lose_ack:
                self.lose_ack = False
                raise OSError('Synthetic lost acknowledgement')
            return {'operation_id': operation}
        if '/operations/' in path:
            return {'status': 'completed'}
        result = dict(self.documents[unquote(path.rsplit('/', 1)[1])])
        if self.corrupt:
            result['original_text'] += 'corrupted'
        if self.corrupt_metadata:
            result['document_metadata'] = {**result['document_metadata'], 'source_timestamp': 'incorrect'}
        return result


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.vault = self.root / 'vault'; self.vault.mkdir()
        self.index = self.root / 'source.sqlite'
        with closing(sqlite3.connect(self.index)) as db, db:
            db.execute('CREATE TABLE notes(path TEXT,digest TEXT,modified REAL)')
        self.job = Migration(self.root / 'migration')

    def note(self, name, body):
        path = self.vault / name
        path.write_bytes(body.encode('utf-8'))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with closing(sqlite3.connect(self.index)) as db, db:
            db.execute('INSERT INTO notes VALUES(?,?,?)', (name, digest, 1797100000))
        return path

    def test_full_text_links_dates_dedup_and_resume_after_lost_ack(self):
        note = self.note('Project.md', '# Proyecto\r\n\r\nTexto completo [[foto.png]]\r\n' + 'Detalle. ' * 500)
        original = note.read_bytes()
        self.job.prepare(self.vault, self.index)
        self.job.prepare(self.vault, self.index)
        self.assertEqual(self.job.summary()['counts'], {'pending': 1})
        link = Link(); link.lose_ack = True
        with self.assertRaises(OSError):
            self.job.run(link, poll=0)
        result = Migration(self.job.state).run(link, poll=0)
        self.assertEqual(result['counts'], {'verified': 1})
        self.assertEqual(len(link.operations), 1)
        self.assertEqual(len(link.documents), 1)
        document = next(iter(link.documents.values()))
        self.assertEqual(document['original_text'].encode(), original)
        self.assertEqual(document['document_metadata']['attachments'], 'references_only')
        self.assertEqual(note.read_bytes(), original)

    def test_secrets_changed_and_unindexed_sources_never_enter_snapshots(self):
        self.note('Secret.md', '{"token":"syntheticSecret123456789"}')
        changed = self.note('Changed.md', 'Original'); changed.write_text('Modified')
        (self.vault / 'Unindexed.md').write_text('Not authorized by source index')
        result = self.job.prepare(self.vault, self.index)
        self.assertEqual(result['counts'], {'blocked': 2})
        self.assertEqual(list((self.job.state / 'snapshots').iterdir()), [])

    def test_corrupted_remote_copy_stops_without_claiming_completion(self):
        self.note('Project.md', 'Synthetic project content')
        self.job.prepare(self.vault, self.index)
        link = Link(); link.corrupt = True
        with self.assertRaises(ValueError):
            self.job.run(link, poll=0)
        self.assertEqual(self.job.summary()['counts'], {'error': 1})
        with self.assertRaises(ValueError):
            self.job.run(link, poll=0)

    def test_wrong_source_date_is_not_accepted_as_a_verified_copy(self):
        self.note('Project.md', 'Synthetic source with an original timestamp')
        self.job.prepare(self.vault, self.index)
        link = Link(); link.corrupt_metadata = True
        with self.assertRaises(ValueError):
            self.job.run(link, poll=0)
        self.assertEqual(self.job.summary()['counts'], {'error': 1})

    def test_gateway_importer_is_scoped_expiring_and_agents_cannot_migrate(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        server.keys = {'obsidian-importer': 'i' * 40, 'karen': 'k' * 40, 'aqua': 'a' * 40}
        server.importer_expires = time.time() + 60
        server.upstream_key = 's' * 40
        cases = [('/migration/obsidian/retain', 'k' * 40, 403),
                 ('/memory/karen/recall', 'i' * 40, 403),
                 ('/memory/obsidian/recall', 'a' * 40, 403)]
        with running(server), redirect_stdout(io.StringIO()), patch('hindsight_memory.bulk_gateway.upstream') as upstream:
            for path, key, code in cases:
                request = Request('http://127.0.0.1:' + str(server.server_port) + path,
                                  data=b'{"query":"test"}', headers={'Authorization': 'Bearer ' + key})
                with self.assertRaises(HTTPError) as error:
                    urlopen(request, timeout=3)
                self.assertEqual(error.exception.code, code); error.exception.close()
            server.importer_expires = 0
            request = Request('http://127.0.0.1:' + str(server.server_port) + '/migration/obsidian/retain',
                              data=b'{}', headers={'Authorization': 'Bearer ' + 'i' * 40})
            with self.assertRaises(HTTPError) as error:
                urlopen(request, timeout=3)
            self.assertEqual(error.exception.code, 401); error.exception.close()
            upstream.assert_not_called()


if __name__ == '__main__':
    unittest.main()
