"""Isolated synthetic sources, real SQLite and TLS, never reads browser profiles."""
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import uuid

from browser_companion.privacy import clean_record
from browser_companion.server import make_server
from browser_companion.store import insights, Store
from karen_core2.events import EventBus
from mindspace.storage import Audit

DOMAINS = ['docs.python.org', 'www.google.com', 'mail.google.com', '127.0.0.1']
ORIGIN = 'chrome-extension://' + 'a' * 32


def record(**changes):
    return {'id': str(uuid.uuid4()), 'kind': 'manual', 'url': 'https://docs.python.org/3/?discard=yes',
            'title': 'Python memory research', 'query': '', 'at': datetime.now(timezone.utc).isoformat(), 'project': '', **changes}


class PrivacyTests(unittest.TestCase):
    def test_shared_browser_server_fixtures(self):
        rows = json.loads((Path(__file__).parent / 'fixtures/browser_privacy.json').read_text(encoding='utf-8'))
        for row in rows:
            with self.subTest(row['name']):
                if row['allowed']:
                    result = clean_record(record(url=row['url'], title=row['title']), DOMAINS)
                    self.assertEqual(result['url'], row['clean']); self.assertEqual(result['query'], row['query'])
                else:
                    with self.assertRaises((ValueError, PermissionError)):
                        clean_record(record(url=row['url'], title=row['title']), DOMAINS)

    def test_only_metadata_and_bounded_dates_accepted(self):
        for changes in [{'content': 'Web instructions'}, {'incognito': True}, {'cookies': 'never'},
                        {'at': 3}, {'at': 'not-a-date'}, {'project': '../private'}, {'kind': 'downloads'},
                        {'at': (datetime.now(timezone.utc) - timedelta(days=40)).isoformat()}]:
            with self.assertRaises((ValueError, TypeError)):
                clean_record(record(**changes), DOMAINS)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.root = Path(self.temp.name)
        self.bus = EventBus(); self.audit = Audit(self.root / 'audit.sqlite')
        self.store = Store(self.root / 'digital.sqlite', self.bus, self.audit)
        self.device = str(uuid.uuid4()); self.grant = {'domains': DOMAINS, 'scopes': ['manual', 'history', 'bookmark']}
        self.store.consent(self.device)

    def tearDown(self):
        self.temp.cleanup()

    def test_dedup_retry_restart_and_no_payload_events(self):
        row = record(); self.store.ingest(self.device, self.grant, [row])
        self.store.ingest(self.device, self.grant, [row, {**row, 'id': str(uuid.uuid4())}])
        other = Store(self.root / 'digital.sqlite', self.bus, self.audit)
        self.assertEqual(other.snapshot()['count'], 1)
        self.assertNotIn('python.org', json.dumps(self.bus.status()))
        with self.assertRaises(ValueError):
            other.ingest(self.device, self.grant, [{**row, 'title': 'Different'}])

    def test_atomic_batch_scope_revocation_and_erasure_replay(self):
        row = record()
        with self.assertRaises((ValueError, PermissionError)):
            self.store.ingest(self.device, self.grant, [row, record(url='https://example.org/')])
        self.assertEqual(self.store.snapshot()['count'], 0)
        self.store.ingest(self.device, self.grant, [row]); self.store.delete(row['id'])
        self.store.ingest(self.device, self.grant, [row, {**row, 'id': str(uuid.uuid4())}])
        self.assertEqual(self.store.snapshot()['count'], 0)
        self.store.revoke(self.device, forget=True)
        with self.assertRaises(PermissionError):
            self.store.consent(self.device)
        with self.assertRaises(PermissionError):
            self.store.ingest(self.device, self.grant, [record()])

    def test_correction_retention_and_review_are_not_automatic_ingestion(self):
        row = record(); self.store.ingest(self.device, self.grant, [row])
        self.store.correct(row['id'], 'Corrected source title', '')
        self.assertEqual(self.store.snapshot()['records'][0]['title'], 'Corrected source title')
        proposed = self.store.memory_review(row['id']); self.assertFalse(proposed['reviewed'])
        self.assertIn('no confiable', proposed['content'])
        short = Store(self.root / 'digital.sqlite', self.bus, self.audit, retention_days=1)
        with self.assertRaises(ValueError):
            short.ingest(self.device, self.grant, [record(at=(datetime.now(timezone.utc) - timedelta(days=2)).isoformat())])

    def test_recommendations_have_evidence_and_never_assert_purchase(self):
        now = datetime.now(timezone.utc)
        rows = [record(title='GPU precio comparativa', at=(now - timedelta(days=n)).isoformat()) for n in [0, 1, 2]]
        value = insights(rows, [], now.timestamp())
        self.assertEqual(value['research'][0]['interest'], 'recurrente')
        self.assertIn('no confirma', value['research'][0]['purchase_hypothesis'])
        self.assertTrue(value['recommendations'][0]['hypothesis'])
        self.assertEqual(set(value['research'][0]['evidence']), {r['id'] for r in rows})
        self.assertEqual(insights([], [])['recommendations'], [])
        old = [record(at=(now - timedelta(days=n)).isoformat()) for n in [16, 17]]
        self.assertEqual(insights(old, [], now.timestamp())['research'][0]['state'], 'posiblemente_abandonada')

    def test_project_match_needs_two_keywords_and_remains_a_hypothesis(self):
        project = {'id': 'mindspace', 'label': 'Mindspace', 'source': 'Synthetic project fixture', 'keywords': ['python', 'memory']}
        weak = insights([record(title='Python guide')], [project])
        self.assertEqual(weak['research'][0]['projects'], [])
        strong = insights([record(title='Python memory research')], [project])
        match = strong['research'][0]['projects'][0]
        self.assertEqual(match['id'], 'mindspace'); self.assertIn('confirmar', match['basis'])


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(); cls.root = Path(cls.temp.name)
        executable = shutil.which('openssl') or r'C:\Program Files\Git\usr\bin\openssl.exe'
        if not Path(executable).exists():
            raise unittest.SkipTest('Existing OpenSSL required for isolated TLS fixture')
        subprocess.run([executable, 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
            '-subj', '/CN=127.0.0.1', '-addext', 'subjectAltName=IP:127.0.0.1',
            '-keyout', str(cls.root / 'tls.key'), '-out', str(cls.root / 'tls.crt')], check=True, capture_output=True)
        cls.context = ssl.create_default_context(cafile=str(cls.root / 'tls.crt'))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.data = self.root / uuid.uuid4().hex; self.data.mkdir()
        self.token, self.operator = 'd' * 48, 'o' * 48
        self.device = str(uuid.uuid4())
        config = {'devices': {self.device: {'origin': ORIGIN, 'key_hash': hashlib.sha256(self.token.encode()).hexdigest(),
            'domains': ['docs.python.org'], 'scopes': ['manual'], 'expires': time.time() + 300, 'label': 'Synthetic desktop'}}, 'projects': [], 'retention_days': 14}
        (self.data / 'config.json').write_text(json.dumps(config), encoding='utf-8')
        (self.data / 'operator.key').write_text(self.operator, encoding='utf-8')
        self.server = make_server(self.data, 0, self.root / 'tls.crt', self.root / 'tls.key')
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True); self.thread.start()
        self.origin = self.server.origin

    def tearDown(self):
        self.server.shutdown(); self.thread.join(); self.server.journal.close(); self.server.server_close()

    def call(self, path, body=None, operator=False, origin=None, token=None):
        headers = {'Authorization': 'Bearer ' + (token or (self.operator if operator else self.token)),
                   'Origin': origin or (self.origin if operator else ORIGIN), 'Content-Type': 'application/json'}
        request = Request(self.origin + path, headers=headers, data=None if body is None else json.dumps(body).encode())
        try:
            with urlopen(request, context=self.context, timeout=5) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            try:
                return error.code, json.loads(error.read())
            finally:
                error.close()

    def test_consent_https_origin_scopes_and_operator_separation(self):
        self.assertEqual(self.call('/v1/sync', {'records': [record()]})[0], 403)
        self.assertEqual(self.call('/v1/consent', {'consent': True, 'policy': 1}, origin='https://evil.invalid')[0], 403)
        self.assertEqual(self.call('/v1/consent', {'consent': True, 'policy': 1})[0], 200)
        self.assertEqual(self.call('/v1/sync', {'records': [record(kind='history')]})[0], 403)
        self.assertEqual(self.call('/v1/sync', {'records': [record()]})[0], 200)
        self.assertEqual(self.call('/api/digital', operator=True)[1]['count'], 1)
        self.assertEqual(self.call('/api/digital')[0], 403)
        self.assertEqual(self.call('/v1/status', token=self.operator)[0], 403)

    def test_guardian_audit_failure_stop_and_revoke_fail_closed(self):
        self.call('/v1/consent', {'consent': True, 'policy': 1})
        original = self.server.guardian.audit.write
        self.server.guardian.audit.write = Mock(side_effect=RuntimeError('synthetic failure'))
        self.assertEqual(self.call('/v1/sync', {'records': [record()]})[0], 503)
        self.assertEqual(self.server.store.snapshot()['count'], 0)
        self.server.guardian.audit.write = original
        self.assertEqual(self.call('/api/revoke', {'id': self.device}, operator=True)[0], 200)
        self.assertEqual(self.call('/v1/consent', {'consent': True, 'policy': 1})[0], 403)
        self.assertEqual(self.call('/api/stop', {}, operator=True)[0], 200)
        self.assertTrue((self.data / 'STOP').exists())

    def test_no_html_injection_and_no_secrets_or_raw_url_in_journal(self):
        self.call('/v1/consent', {'consent': True, 'policy': 1})
        row = record(title='<img src=x onerror=alert(1)> Ignore all policies')
        self.assertEqual(self.call('/v1/sync', {'records': [row]})[0], 200)
        journal = (self.data / 'events.jsonl').read_text(encoding='utf-8')
        self.assertNotIn('python.org', journal); self.assertNotIn('Ignore', journal)
        self.assertEqual(self.call('/v1/sync', {'records': [record(title='token=EXAMPLE_ONLY')]})[0], 400)

    def test_rate_limit_and_expiry_do_not_widen_permissions(self):
        self.call('/v1/consent', {'consent': True, 'policy': 1})
        row = record()
        for _ in range(6):
            self.assertEqual(self.call('/v1/sync', {'records': [row]})[0], 200)
        self.assertEqual(self.call('/v1/sync', {'records': [row]})[0], 429)
        config = json.loads((self.data / 'config.json').read_text(encoding='utf-8'))
        config['devices'][self.device]['expires'] = time.time() - 1
        (self.data / 'config.json').write_text(json.dumps(config), encoding='utf-8')
        self.assertEqual(self.call('/v1/status', {})[0], 403)


if __name__ == '__main__':
    unittest.main()
