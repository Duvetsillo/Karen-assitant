import json
import secrets
import tempfile
import time
import unittest
from pathlib import Path

from mindspace.core import Core, GuardianClient, serve as serve_core
from mindspace.guardian import Guardian, serve as serve_guardian
from mindspace.resident_inference import OutputLimitError
from qa.test_mindspace import FixtureBridge, http, running, uid
from server_neural import Sampler


class ExecutorTests(unittest.TestCase):
    def setup_instance(self, blocked=False, adapter=None):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = root / 'world.sqlite'
        self.adapter = adapter or FixtureBridge(block=blocked)
        self.guardian = Guardian(root / 'audit.sqlite', root / 'STOP', {'aqua': self.adapter})
        self.token, internal = secrets.token_urlsafe(40), secrets.token_urlsafe(40)
        guardian_service = self.enterContext(running(serve_guardian(self.guardian, internal, 0)))
        self.client = GuardianClient(internal, guardian_service.server_port)
        self.core = Core(self.path, self.client, executor_node='server-qa')
        self.addCleanup(self.core.close)
        self.observer = secrets.token_urlsafe(40)
        self.service = self.enterContext(running(serve_core(self.core, self.token, 0, self.observer)))
        self.project, self.task = uid(), uid()
        create = {'id': uid(), 'project': self.project, 'action': 'create', 'actor': 'karen', 'recipient': 'karen',
                  'objective': 'Inspect synthetic input',
                  'tasks': [{'id': self.task, 'agent': 'aqua', 'context': 'Review the supplied evidence',
                             'expected': 'Summary', 'depends_on': [], 'priority': 2, 'seconds': 20}]}
        self.assertEqual(http(self.service, '/api/project', self.token, create)[0], 201)
        self.assertEqual(http(self.service, '/api/execution', payload=self.request())[0], 401)
        self.assertEqual(http(self.service, '/api/execution', self.token, self.request())[0], 202)

    def request(self):
        return {'project': self.project, 'task': self.task}

    def wait_for(self, check):
        deadline = time.monotonic() + 7
        while time.monotonic() < deadline:
            actual = check()
            if actual:
                return actual
            time.sleep(.025)
        self.fail('Timed out waiting for worker state')

    def test_real_http_executor_persists_result_and_needs_no_open_view(self):
        self.setup_instance()
        runs = self.wait_for(lambda: [run for run in self.core.executor.runs(self.project) if run['outcome'] == 'complete'])
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]['node'], 'server-qa')
        self.assertEqual(self.core.projects.read(self.project)['tasks'][0]['result'], 'Synthetic reply')
        code, payload, _ = http(self.service, '/api/library?source=archive&q=Inspect&offset=0', self.token)
        self.assertEqual(code, 200)
        item = json.loads(payload)['items'][0]
        self.assertEqual(item['id'], self.project + '/' + self.task)
        result_url = '/api/library/preview?source=archive&id=' + item['id']
        self.assertEqual(http(self.service, result_url)[0], 401)
        self.assertEqual(json.loads(http(self.service, result_url, self.token)[1])['text'], 'Synthetic reply')
        self.assertEqual(self.adapter.calls, 1)

    def test_output_budget_requires_review_without_repeating_the_same_request(self):
        class Truncated(FixtureBridge):
            def stream(self, history, text, cancel):
                self.calls += 1
                yield {'type': 'text', 'text': 'Partial result'}
                raise OutputLimitError()

        self.setup_instance(adapter=Truncated())
        self.wait_for(lambda: self.core.projects.read(self.project)['tasks'][0]['state'] == 'exhausted')
        [run] = self.core.executor.runs(self.project)
        self.assertEqual(run['failure'], 'output_limit')
        self.assertGreater(run['input_chars'], 0)
        self.assertEqual(self.adapter.calls, 1)
        self.assertIsNone(self.core.projects.read(self.project)['tasks'][0]['result'])

    def test_activity_requires_guardian_and_revocation_blocks_current_and_future_dispatch(self):
        self.setup_instance(blocked=True)
        job = self.wait_for(lambda: self.core.snapshot()['active_jobs'])[0]
        self.assertEqual((job['node'], job['project_id'], job['task_id']), ('server-qa', self.project, self.task))
        self.assertEqual(http(self.service, '/api/execution/telemetry', self.token)[0], 401)
        self.assertEqual(http(self.service, '/api/snapshot', self.observer)[0], 401)
        sampler = Sampler('unrelated', execution_observer=(self.service.server_port, self.observer))
        projection = sampler.read_execution()
        self.assertEqual(projection['active'], ['aqua'])
        self.assertNotIn(self.task, json.dumps(projection))
        self.assertNotIn('Review the supplied evidence', json.dumps(projection))
        self.assertEqual(http(self.service, '/api/execution/revoke', self.token, {})[0], 200)
        self.assertEqual(self.core.snapshot()['active_jobs'], [])
        self.assertEqual(sampler.read_execution()['active'], [])
        self.wait_for(lambda: [run for run in self.core.executor.runs(self.project) if run['outcome'] == 'interrupted'])
        self.assertEqual(self.core.projects.read(self.project)['tasks'][0]['result'], None)
        self.assertEqual(self.adapter.calls, 1)
        self.core.close()
        recovered = Core(self.path, self.client, executor_node='server-qa')
        try:
            self.assertTrue(recovered.executor.status()['revoked'])
            self.assertFalse(recovered.snapshot()['active_jobs'])
        finally:
            recovered.close()
