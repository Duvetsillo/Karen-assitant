"""Shadow memory boundaries; no personal data or model inference."""
import json
import io
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from hindsight_memory.guard import retain_item, checked_text
from hindsight_memory.inference import validate
from hindsight_memory.gateway import Handler
from hindsight_memory.obsidian import stage_server_note
from server_knowledge import VaultIndex
import hashlib
from http.server import ThreadingHTTPServer
from qa.test_mindspace import running


class MemoryTests(unittest.TestCase):
    def record(self):
        return {'id': 'test-1', 'content': 'El prototipo Orion utiliza el puerto 9472.',
                'source': 'qa:synthetic', 'timestamp': '2026-12-12T08:00:00-04:00',
                'author': 'QA', 'reviewed': True}

    def test_provenance_deduplication_and_corrections(self):
        item, operation = retain_item(self.record())
        self.assertEqual((item, operation), retain_item(self.record()))
        revised = {**self.record(), 'content': 'El puerto correcto es 9473.'}
        self.assertNotEqual(retain_item(revised)[0]['document_id'], item['document_id'])
        self.assertEqual(item['metadata']['verification'], 'source_reported')
        self.assertEqual(item['metadata']['source'], 'qa:synthetic')
        scoped = [retain_item(self.record(), bank)[1] for bank in ['karen', 'aqua', 'rebecca', 'shared']]
        self.assertEqual(len(set(scoped)), 4)
        self.assertEqual(scoped[0], operation)

    def test_rejects_secrets_unreviewed_and_undated_records(self):
        for field, value in [('content', 'token=supersecreto123456789'),
                             ('source', 'password=abcdef123456'), ('reviewed', False),
                             ('timestamp', '2026-12-12'), ('timestamp', None)]:
            with self.subTest(field=field), self.assertRaises((ValueError, TypeError)):
                retain_item({**self.record(), field: value})
        for content in ['-----BEGIN OPENSSH PRIVATE KEY-----', 'Bearer abcdefghijklmnopqrstuv',
                        'sk-abcdefghijklmnopqrstuvwxyz', '{"token": "syntheticValue123456789"}',
                        "{'password': 'syntheticValue123456789'}"]:
            with self.subTest(content=content), self.assertRaises(ValueError):
                checked_text(content, 300)

    def test_inference_is_cpu_bounded_and_preserves_schema(self):
        schema = {'type': 'object', 'properties': {'facts': {'type': 'array'}}}
        value = validate({'model': 'qwen3.5:4b', 'messages': [{'role': 'user', 'content': 'data'}],
                          'format': schema, 'think': True, 'options': {'num_gpu': 99, 'num_ctx': 999999}})
        self.assertEqual(value['options']['num_gpu'], 0)
        self.assertEqual(value['options']['num_ctx'], 16384)
        self.assertEqual(value['format'], schema)
        self.assertFalse(value['think'])
        for extra in [{'model': 'qwen3.5:9b'}, {'options': {'num_predict': 10000}},
                      {'messages': [{'role': 'tool', 'content': 'execute'}]}]:
            with self.assertRaises(ValueError):
                validate({'model': 'qwen3.5:4b', 'messages': [{'role': 'user', 'content': 'data'}], **extra})

    def test_server_obsidian_reuses_read_only_index_and_requires_fresh_allowed_source(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); vault = root / 'vault'; vault.mkdir()
            note = vault / 'Project.md'; note.write_text('# Project\nFaro usa PostgreSQL.', encoding='utf-8')
            index = root / 'index.sqlite'
            original = VaultIndex(vault, index)
            original.refresh()
            before = hashlib.sha256(index.read_bytes()).hexdigest()
            record = stage_server_note(vault, index, 'Project.md')
            self.assertFalse(record['reviewed'])
            self.assertIn('Faro', record['content'])
            self.assertEqual(hashlib.sha256(index.read_bytes()).hexdigest(), before)
            for forbidden in ['../outside.md', '.obsidian/config.md', 'Unindexed.md']:
                with self.subTest(path=forbidden), self.assertRaises((PermissionError, OSError)):
                    stage_server_note(vault, index, forbidden)
            note.write_text('Source changed without index refresh.', encoding='utf-8')
            with self.assertRaises(PermissionError):
                stage_server_note(vault, index, 'Project.md')

    def test_bank_permissions_fail_before_any_upstream_call(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        server.keys = {name: name * 40 for name in ['karen', 'aqua', 'rebecca', 'admin']}
        server.upstream_key = 'upstream' * 10
        audit = io.StringIO()
        with running(server), redirect_stdout(audit), patch('hindsight_memory.gateway.urllib.request.urlopen') as upstream:
            for path, token, expected in [('/memory/rebecca/recall', 'karen' * 40, 403),
                                          ('/memory/shared/retain', 'aqua' * 40, 403),
                                          ('/memory/karen/recall', 'invalid', 401),
                                          ('/v1/default/banks', 'admin' * 40, 404),
                                          ('/memory/../reflect', 'admin' * 40, 404)]:
                request = Request('http://127.0.0.1:' + str(server.server_port) + path,
                                  data=b'{"query":"test"}', headers={'Authorization': 'Bearer ' + token})
                # Keep the real client function: only the gateway's upstream is mocked.
                with self.assertRaises(HTTPError) as error:
                    urlopen(request, timeout=3)
                self.assertEqual(error.exception.code, expected)
                error.exception.close()
            upstream.assert_not_called()
        events = [json.loads(line) for line in audit.getvalue().splitlines()]
        self.assertEqual(events[0]['actor'], 'karen')
        self.assertEqual(events[0]['bank'], 'rebecca')
        self.assertEqual(events[0]['status'], 403)
        self.assertNotIn('query', events[0])
        self.assertNotIn('Authorization', audit.getvalue())
        self.assertNotIn('upstream' * 10, audit.getvalue())


if __name__ == '__main__':
    unittest.main()
