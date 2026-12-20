"""Real loopback Core/Guardian, temporary storage and synthetic workers."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from decimal import Decimal
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from mindspace.core import Core, GuardianClient, serve as serve_core
from mindspace.guardian import Guardian, serve as serve_guardian
from qa.test_finance_preview import BANK, Fernet, evidence, fixture_ledger
from qa.test_mindspace import http, running, uid


class ProjectTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory)
        self.token, self.internal = secrets.token_urlsafe(40), secrets.token_urlsafe(40)
        self.guardian = Guardian(self.root / 'audit.sqlite', self.root / 'STOP')
        service = self.enterContext(running(serve_guardian(self.guardian, self.internal, 0)))
        self.client = GuardianClient(self.internal, service.server_port)
        self.path = self.root / 'world.sqlite'
        self.project = uid()
        self.tasks = []
        for agent, context, expected in [
            ('rebecca', 'Conciliar avisos sintéticos', 'Totales por período'),
            ('aqua', 'Comparar totales conciliados', 'Variación por moneda'),
            ('karen', 'Sintetizar la comparación', 'Informe con cobertura'),
        ]:
            self.tasks.append({'id': uid(), 'agent': agent, 'context': context, 'expected': expected,
                               'depends_on': [self.tasks[-1]['id']] if self.tasks else [],
                               'priority': 2, 'seconds': 30})
        self.create = {'id': uid(), 'project': self.project, 'action': 'create', 'actor': 'karen',
                       'recipient': 'karen', 'objective': 'Comparar gastos sintéticos', 'tasks': self.tasks}

    @contextmanager
    def server(self):
        core = Core(self.path, self.client)
        try:
            with running(serve_core(core, self.token, 0)) as service:
                yield service
        finally:
            core.close()

    def command(self, action, index, **fields):
        task = self.tasks[index]
        return {'id': uid(), 'project': self.project, 'action': action, 'actor': task['agent'],
                'recipient': task['agent'], 'task': task['id'], **fields}

    def post(self, service, data):
        return http(service, '/api/project', self.token, data)[0]

    def read(self, service):
        status, body, _ = http(service, '/api/project?id=' + self.project, self.token)
        self.assertEqual(status, 200)
        return json.loads(body)

    @unittest.skipUnless(Fernet, 'cryptography optional for encrypted preview')
    def test_synthetic_expenses_through_reopened_core(self):
        with self.server() as service:
            self.assertEqual(http(service, '/api/project?id=' + self.project)[0], 401)
            self.assertEqual(http(service, '/api/project', self.internal, self.create)[0], 401)
            self.assertEqual(self.post(service, self.create), 201)
            self.assertEqual(self.post(service, self.create), 200)
            self.assertEqual(self.post(service, self.create | {'objective': 'Changed'}), 409)
            self.assertEqual(self.post(service, self.command('claim', 1)), 409)
            rebecca = self.command('claim', 0)
            self.assertEqual(self.post(service, rebecca), 201)
            with closing(sqlite3.connect(':memory:')) as db:
                ledger = fixture_ledger(db, Fernet.generate_key())
                self.assertEqual(ledger.ingest(BANK, evidence('a', amount='100.00')), 'recorded')
                newer = evidence('b', amount='125.00', ref='TX-B2', when='2026-12-01')
                self.assertEqual(ledger.ingest(BANK, newer), 'recorded')
                self.assertEqual(ledger.ingest(BANK, newer | {'id': 'c'}), 'duplicate')
                figures = {month: ledger.monthly(month)['totals']['DOP']['net']
                           for month in ('2026-11', '2026-12')}
            self.assertEqual(self.post(service, self.command('finish', 0, claim=rebecca['id'],
                                                             result=json.dumps(figures))), 201)

        with self.server() as service:
            self.assertEqual([task['state'] for task in self.read(service)['tasks']],
                             ['complete', 'queued', 'queued'])
            aqua = self.command('claim', 1)
            self.assertEqual(self.post(service, aqua), 201)
            result = json.loads(self.read(service)['tasks'][0]['result'])
            delta = Decimal(result['2026-12']) - Decimal(result['2026-11'])
            self.assertEqual(self.post(service, self.command('finish', 1, claim=aqua['id'],
                                                             result=str(delta))), 201)
            karen = self.command('claim', 2)
            self.assertEqual(self.post(service, karen), 201)
            report = 'Cobertura sintética parcial. Variación DOP: ' + self.read(service)['tasks'][1]['result']
            self.assertEqual(self.post(service, self.command('finish', 2, claim=karen['id'],
                                                             result=report)), 201)
            output = self.read(service)
            self.assertEqual(output['tasks'][2]['result'], 'Cobertura sintética parcial. Variación DOP: 25.00')
            self.assertEqual([event['actor'] for event in output['events']],
                             ['karen', 'rebecca', 'rebecca', 'aqua', 'aqua', 'karen', 'karen'])
            self.assertNotIn('125.00', str(self.guardian.audit.recent()))

    def test_concurrent_claim_expiry_stale_result_and_stop(self):
        clock = 2_000_000_000
        with self.server() as service, patch('mindspace.projects.time.time', return_value=clock) as now:
            self.assertEqual(self.post(service, self.create), 201)
            candidates = [self.command('claim', 0), self.command('claim', 0)]
            with ThreadPoolExecutor(max_workers=2) as pool:
                responses = list(pool.map(lambda item: self.post(service, item), candidates))
            self.assertEqual(sorted(responses), [201, 409])
            old_claim = candidates[responses.index(201)]['id']
            now.return_value += 31
            self.assertEqual(self.read(service)['tasks'][0]['state'], 'interrupted')
            new_claim = self.command('claim', 0)
            self.assertEqual(self.post(service, new_claim), 201)
            self.assertEqual(self.post(service, self.command('finish', 0, claim=old_claim, result='stale')), 409)
            self.assertEqual(http(service, '/api/stop', self.token, {})[0], 200)
            self.assertEqual(self.post(service, self.command('finish', 0, claim=new_claim['id'], result='late')), 403)
            cancel = self.command('cancel', 0) | {'actor': 'karen'}
            self.assertEqual(self.post(service, cancel), 201)
            self.assertEqual([task['state'] for task in self.read(service)['tasks']], ['cancelled'] * 3)

    def test_invalid_dependency_and_suspended_participant_rejected(self):
        with self.server() as service:
            unordered = self.create | {'tasks': self.tasks[::-1]}
            self.assertEqual(self.post(service, unordered), 400)
            (self.root / 'SUSPEND-aqua').touch()
            self.assertEqual(self.post(service, self.create), 403)
            self.assertEqual(http(service, '/api/project?id=' + self.project, self.token)[0], 404)
            self.assertEqual(self.guardian.audit.recent()[0]['decision'], 'denied')

    def test_attempt_budget_is_persistent_and_other_founders_cannot_cancel(self):
        with patch('mindspace.projects.time.time', return_value=2_000_000_000) as now:
            with self.server() as service:
                self.assertEqual(self.post(service, self.create), 201)
                self.assertEqual(self.post(service, self.command('cancel', 0) | {'actor': 'aqua'}), 409)
                for _ in range(3):
                    self.assertEqual(self.post(service, self.command('claim', 0)), 201)
                    now.return_value += 31
            with self.server() as service:
                self.assertEqual(self.read(service)['tasks'][0]['state'], 'exhausted')
                self.assertEqual(self.post(service, self.command('claim', 0)), 409)

    @unittest.skipUnless(Fernet, 'cryptography optional for encrypted preview')
    def test_product_finance_demo_executes_once_per_command_and_reopens(self):
        def demo(service, action, request_id=None):
            response, body, _ = http(service, '/api/workspace/demo', self.token,
                                     {'id': request_id or uid(), 'project': self.project, 'action': action})
            self.assertEqual(response, 200)
            return json.loads(body)

        with self.server() as service:
            self.assertEqual(http(service, '/api/projects')[0], 401)
            initial = demo(service, 'create')
            self.assertTrue(initial['synthetic_finance'])
            first = uid()
            progressed = demo(service, 'step', first)
            self.assertEqual(progressed, demo(service, 'step', first))
            self.assertEqual(progressed['tasks'][0]['state'], 'complete')
        with self.server() as service:
            demo(service, 'step')
            final = demo(service, 'step')
            self.assertEqual(json.loads(final['tasks'][-1]['result'])['delta'], '25.00')
            code, body, _ = http(service, '/api/projects', self.token)
            self.assertEqual(code, 200)
            self.assertEqual(json.loads(body)['projects'][0]['completed'], 3)

    def test_meeting_orders_participants_and_persists_an_explicit_record(self):
        request = {'id': uid(), 'project': self.project, 'objective': 'Revisar capacidad',
                   'participants': ['rebecca', 'karen'], 'agenda': ['Comparar evidencia'], 'seconds': 35}
        with self.server() as service, patch('mindspace.projects.time.time', return_value=2_000_000_000) as now:
            code, body, _ = http(service, '/api/meeting', self.token, request)
            self.assertEqual(code, 200)
            meeting = json.loads(body)
            self.assertEqual(meeting['meeting']['tokens'], 512)
            commands = [{'project': self.project, 'task': task['id'], 'actor': task['agent'], 'recipient': task['agent']}
                        for task in meeting['tasks']]
            self.assertEqual(self.post(service, commands[1] | {'id': uid(), 'action': 'claim'}), 409)
            for command in commands:
                claim = uid()
                self.assertEqual(self.post(service, command | {'id': claim, 'action': 'claim'}), 201)
                now.return_value += 10
                self.assertEqual(self.post(service, command | {'id': uid(), 'action': 'finish',
                                                               'claim': claim, 'result': 'Aporte de prueba'}), 201)
            record = {'id': uid(), 'project': self.project, 'actor': 'karen', 'recipient': 'karen',
                      'action': 'meeting_record', 'summary': 'Tipo de prueba documentado',
                      'decisions': ['Mantener el piloto'], 'actions': ['Verificar disco']}
            self.assertEqual(self.post(service, record), 201)
            self.assertEqual(self.post(service, record | {'id': uid()}), 409)
        with self.server() as service:
            saved = self.read(service)['meeting']
            self.assertEqual(saved['agenda'], request['agenda'])
            self.assertEqual(saved['record']['actions'], ['Verificar disco'])

    def test_meeting_does_not_retry_or_schedule_after_deadline(self):
        request = {'id': uid(), 'project': self.project, 'objective': 'Revisar límite',
                   'participants': ['rebecca', 'karen'], 'agenda': ['Probar caducidad'], 'seconds': 30}
        with self.server() as service, patch('mindspace.projects.time.time', return_value=2_000_000_000) as now:
            code, body, _ = http(service, '/api/meeting', self.token, request)
            self.assertEqual(code, 200)
            task = json.loads(body)['tasks'][0]
            command = {'project': self.project, 'task': task['id'], 'actor': task['agent'],
                       'recipient': task['agent'], 'action': 'claim'}
            self.assertEqual(self.post(service, command | {'id': uid()}), 201)
            now.return_value += 31
            self.assertTrue(self.read(service)['meeting']['elapsed'])
            self.assertEqual(self.read(service)['tasks'][0]['state'], 'exhausted')
            self.assertEqual(self.post(service, command | {'id': uid()}), 409)
