from contextlib import ExitStack
from io import BytesIO
from importlib.util import find_spec
import json
from pathlib import Path
import secrets
import tempfile
import unittest
from xml.etree import ElementTree
from zipfile import ZipFile

from mindspace.core import Core, GuardianClient, serve as serve_core
from mindspace.guardian import Guardian, serve as serve_guardian
from qa.test_mindspace import http, running, uid


class PersonalTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.database = root / 'world.sqlite'
        self.stack = self.enterContext(ExitStack())
        self.operator, internal = secrets.token_urlsafe(40), secrets.token_urlsafe(40)
        self.guardian = Guardian(root / 'audit.sqlite', root / 'STOP')
        backend = self.stack.enter_context(running(serve_guardian(self.guardian, internal, 0)))
        self.core = Core(self.database, GuardianClient(internal, backend.server_port))
        self.stack.callback(self.core.close)
        self.service = self.stack.enter_context(running(serve_core(self.core, self.operator, 0)))

    def call(self, route, payload=None):
        code, content, _ = http(self.service, route, self.operator, payload)
        return code, json.loads(content)

    def test_all_plan_levels_are_previewed_without_execution(self):
        cases = [('Estado del equipo', 0, []), ('Explica la evidencia', 1, ['karen']),
                 ('Pide una segunda opinión a Rebecca', 2, ['rebecca', 'karen']),
                 ('Investiga y prepara un informe', 3, ['aqua', 'rebecca', 'karen']),
                 ('Prepara una reunión', 4, ['rebecca', 'aqua', 'karen']),
                 ('Prepara un informe de la reunión anterior', 1, ['karen'])]
        for text, level, agents in cases:
            code, plan = self.call('/api/plan/preview', {'text': text})
            self.assertEqual((code, plan['level'], plan['agents']), (200, level, agents))
        self.assertEqual(self.core.projects.counts()['projects'], 0)
        self.assertFalse(self.guardian.audit.recent())

    def test_confirmed_plan_is_idempotent_and_preserves_dependencies(self):
        text = 'Investiga y prepara un informe'
        change = {'text': text, 'project': uid(), 'id': uid(), 'level': 1}
        self.assertEqual(self.call('/api/plan', change)[0], 409)
        command = change | {'level': 3}
        code, saved = self.call('/api/plan', command)
        self.assertEqual(code, 200)
        self.assertEqual(self.call('/api/plan', command)[1], saved)
        self.assertEqual([task['agent'] for task in saved['tasks']], ['aqua', 'rebecca', 'karen'])
        self.assertEqual(saved['tasks'][-1]['depends_on'], [saved['tasks'][1]['id']])
        self.assertEqual(self.core.projects.counts()['projects'], 1)

    def test_local_observation_and_unverified_inventory_are_distinct(self):
        self.assertEqual(http(self.service, '/api/devices')[0], 401)
        self.assertEqual(self.call('/api/devices')[1]['devices'], [])
        observe = {'action': 'observe-local'}
        first = self.call('/api/devices', observe)[1]['id']
        self.assertEqual(self.call('/api/devices', observe)[1]['id'], first)
        declaration = {'id': uid(), 'name': 'NAS de prueba', 'method': 'nas', 'location': 'Casa',
                       'capabilities': ['inventory']}
        self.assertEqual(self.call('/api/devices', {'action': 'register', 'device': declaration})[0], 201)
        self.assertEqual(self.call('/api/devices', {'action': 'register', 'device': declaration})[0], 409)
        states = {device['method']: device for device in self.call('/api/devices')[1]['devices']}
        self.assertEqual(states['local']['availability'], 'observed')
        self.assertIsNone(states['nas']['last_seen'])
        self.assertEqual(states['nas']['permission'], 'requires_approval')
        self.guardian.stop()
        self.assertEqual(self.call('/api/devices', observe)[0], 403)

    def test_integration_catalogue_does_not_grant_or_claim_live_connections(self):
        self.assertEqual(http(self.service, '/api/integrations')[0], 401)
        code, catalogue = self.call('/api/integrations')
        self.assertEqual(code, 200)
        self.assertTrue({'gmail', 'icloud', 'whatsapp', 'university', 'windows'} <=
                        {item['id'] for item in catalogue['integrations']})
        self.assertTrue(all(item['live'] == 'unverified' for item in catalogue['integrations']))

    def test_conversation_delegation_is_idempotent_and_isolated_from_quick_reads(self):
        route = '/api/personal/turn'
        data = {'id': uid(), 'text': 'Karen, ¿qué dispositivos están conectados?'}
        self.assertEqual(http(self.service, route, payload=data)[0], 401)
        self.assertEqual(self.call(route, data)[0], 200)
        self.assertEqual(self.call(route, data | {'text': '¿Qué tengo pendiente hoy?'})[1], {'handled': False})
        self.assertIsNone(self.core.projects.read(data['id']))
        command = {'id': uid(), 'text': 'Karen, dile agua que investigue capacidad del servidor.'}
        result = self.call(route, command)[1]
        self.assertEqual(result['project'], command['id'])
        self.assertFalse(result['dispatched'])
        self.assertEqual(self.call(route, command)[1], result)
        self.assertEqual(self.call(route, command | {'text': 'Analiza otra cosa'})[0], 409)
        project = self.core.projects.read(command['id'])
        self.assertEqual([task['agent'] for task in project['tasks']], ['aqua', 'karen'])
        self.assertIn('pendiente', self.call(route, {'id': uid(), 'text': 'Estado del último trabajo'})[1]['text'])

    def test_proxmox_observation_changes_state_without_granting_control(self):
        source = {'profile': 'verified-host', 'guest': 101, 'status': 'running', 'addresses': ['192.0.2.4']}
        request = {'action': 'observe-proxmox', 'observation': source}
        code, created = self.call('/api/devices', request)
        self.assertEqual(code, 200)
        [device] = self.call('/api/devices')[1]['devices']
        self.assertEqual(device['id'], created['id'])
        self.assertEqual(device['addresses'], ['192.0.2.4'])
        self.assertIsNone(device['control'])
        self.assertEqual(device['permission'], 'read_inventory')
        stopped = request | {'observation': source | {'status': 'stopped', 'addresses': []}}
        self.assertEqual(self.call('/api/devices', stopped)[1]['id'], created['id'])
        [device] = self.call('/api/devices')[1]['devices']
        self.assertEqual(device['availability'], 'offline')
        self.assertEqual(device['addresses'], [])

    def test_synthetic_exports_are_operator_only_and_aggregate(self):
        project = uid()
        request = {'project': project, 'action': 'create', 'id': uid()}
        self.assertEqual(self.call('/api/workspace/demo', request)[0], 200)
        prefix = '/api/project/report?id=' + project + '&format='
        self.assertEqual(http(self.service, prefix + 'xlsx', self.operator)[0], 403)
        for _ in range(3):
            self.assertEqual(self.call('/api/workspace/demo', request | {'action': 'step', 'id': uid()})[0], 200)
        self.assertEqual(http(self.service, prefix + 'csv')[0], 401)
        formats = [('csv', b'DOP,25.00'), ('md', b'DOP | 25.00'), ('xlsx', b'PK')]
        if find_spec('PIL'):
            formats.append(('pdf', b'%PDF'))
        for format, value in formats:
            code, payload, _ = http(self.service, prefix + format, self.operator)
            self.assertEqual(code, 200)
            self.assertIn(value, payload)
            self.assertNotIn(b'TX-B1', payload)
            if format == 'xlsx':
                with ZipFile(BytesIO(payload)) as package:
                    self.assertIsNone(package.testzip())
                    table = ElementTree.fromstring(package.read('xl/worksheets/sheet1.xml'))
                    self.assertEqual([item.text for item in table.findall('.//{*}v')], ['100.00', '125.00', '25.00'])
