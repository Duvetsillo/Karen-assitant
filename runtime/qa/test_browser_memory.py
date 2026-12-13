"""Document-only memory consent, durable outbox and erasure ordering."""
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
import uuid

from browser_companion.memory import Mirror
from browser_companion.memory_gateway import document
from browser_companion.store import Store
from karen_core2.events import EventBus
from mindspace.storage import Audit


class FakeAuthority:
    def __init__(self, device):
        self.device, self.enabled, self.stopped = device, True, False

    def request(self, operation, **fields):
        if operation == 'memory-devices':
            return {'devices': [self.device] if self.enabled else []}
        if operation == 'latch':
            return {'stopped': self.stopped}
        if operation == 'memory-scope' and self.enabled and not self.stopped:
            return {'records': fields['records']}
        raise PermissionError('No memory permission')


class FakeMemory:
    def __init__(self):
        self.documents, self.pending, self.calls = {}, {}, []
        self.completed = False

    def request(self, path, body=None):
        self.calls.append(path)
        if path == 'retain':
            item, operation = document(body['device'], body['day'], body['records'], body['generation'])
            self.pending[operation] = item
            return {'document_id': item['document_id'], 'operation_id': operation}
        if path.startswith('operations/'):
            item = self.pending[path.split('/')[1]]
            if self.completed:
                self.documents[item['document_id']] = item
            return {'status': 'completed' if self.completed else 'pending'}
        if path.startswith('documents/'):
            from urllib.parse import unquote
            return {'present': unquote(path[len('documents/'):]) in self.documents}
        if path == 'delete':
            self.documents.pop(body['document_id'], None)
            return {'deleted': True}
        raise ValueError('Unsupported fake transport')


class BrowserMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.root = Path(self.temp.name)
        self.store = Store(self.root / 'data.sqlite', EventBus(), Audit(self.root / 'audit.sqlite'))
        self.device = str(uuid.uuid4()); self.store.consent(self.device)
        self.authority, self.memory = FakeAuthority(self.device), FakeMemory()
        self.mirror = Mirror(self.store, self.authority, self.memory)
        self.row = {'id': str(uuid.uuid4()), 'kind': 'manual', 'url': 'https://docs.python.org/3/',
            'title': 'Python memory', 'query': '', 'at': datetime.now(timezone.utc).isoformat(), 'project': ''}
        self.store.ingest(self.device, {'domains': ['docs.python.org'], 'scopes': ['manual']}, [self.row])

    def tearDown(self):
        self.temp.cleanup()

    def test_single_async_document_is_durable_and_no_llm_or_observation_operation_exists(self):
        self.mirror.step(); self.assertEqual(self.memory.calls, ['retain'])
        other = Mirror(self.store, self.authority, self.memory)
        other.step(); self.assertEqual(self.memory.calls[-1].split('/')[0], 'operations')
        self.memory.completed = True; other.step()
        self.assertEqual(len(other.references([self.device])), 1)
        self.assertFalse(other.status()['automatic_generation'])
        self.assertNotIn('reflect', self.memory.calls)

    def test_revocation_waits_for_inflight_completion_then_erases_and_does_not_retain(self):
        self.mirror.step(); self.authority.enabled = False
        self.mirror.step(); self.assertNotIn('delete', self.memory.calls)
        self.memory.completed = True; self.mirror.step(); self.mirror.step(); self.mirror.step()
        self.assertEqual(self.memory.documents, {})
        self.assertEqual(self.memory.calls.count('retain'), 1)

    def test_correction_uses_new_generation_and_deleted_sources_are_not_referenced(self):
        self.mirror.step(); self.memory.completed = True; self.mirror.step()
        first = next(iter(self.memory.documents))
        self.store.correct(self.row['id'], 'Corrected Python memory', '')
        self.assertEqual(self.mirror.references([self.device]), [])
        self.mirror.step(); self.mirror.step(); self.mirror.step()
        second = next(iter(self.memory.documents)); self.assertNotEqual(first, second)
        self.store.delete(self.row['id']); self.mirror.step(); self.mirror.step()
        self.assertEqual(self.memory.documents, {})

    def test_stop_blocks_new_memory_without_blocking_erasure_of_revoked_data(self):
        self.authority.stopped = True; self.mirror.step(); self.assertEqual(self.memory.calls, [])
        self.authority.stopped = False; self.mirror.step(); self.memory.completed = True; self.mirror.step()
        self.authority.stopped = True; self.authority.enabled = False
        self.mirror.step(); self.assertEqual(self.memory.documents, {})

    def test_document_id_and_operation_are_stable_for_retry_but_not_for_recreation(self):
        day = self.row['at'][:10]
        one, operation = document(self.device, day, [self.row], 1)
        retry, again = document(self.device, day, [self.row], 1)
        newer, _ = document(self.device, day, [self.row], 2)
        self.assertEqual(one['document_id'], retry['document_id']); self.assertEqual(operation, again)
        self.assertNotEqual(one['document_id'], newer['document_id'])
        self.assertEqual(one['metadata']['verification'], 'source_reported')


if __name__ == '__main__':
    unittest.main()
