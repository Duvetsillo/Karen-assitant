import os
import asyncio
import threading
import tempfile
import unittest
from unittest.mock import Mock, patch, AsyncMock
from pathlib import Path

from server_environment import EnvironmentStore, HomeAssistant, Proxmox, endpoint, infrastructure, mirror_home


class EnvironmentTests(unittest.TestCase):
    def test_tls_redirects_and_credentials_do_not_leak(self):
        for url in ['http://lan:8123', 'https://user:pass@host', 'https://host/path']:
            with self.assertRaises(ValueError):
                endpoint(url)
        with self.assertRaises(ValueError):
            Proxmox('https://host', 'synthetic', ca=False)
        session = Mock()
        session.get.return_value.status_code = 302
        source = Proxmox('https://host', 'synthetic', session=session)
        self.assertFalse(source.snapshot('node')['available'])
        self.assertFalse(session.get.call_args.kwargs['allow_redirects'])
        self.assertTrue(session.get.call_args.kwargs['verify'])

    def test_missing_token_is_not_a_healthy_empty_node(self):
        with patch.dict(os.environ, {}, clear=True):
            result = infrastructure({'node': {'url': 'https://host', 'token_env': 'EXAMPLE_TOKEN'}})
        self.assertEqual(result[0]['error'], 'credential_missing')
        with patch.dict(os.environ, {'EXAMPLE_TOKEN': 'synthetic'}, clear=True):
            results = infrastructure({'invalid': {'url': 'http://lan', 'token_env': 'EXAMPLE_TOKEN'},
                                      'unconfigured': {'url': 'https://host', 'token_env': 'ABSENT'}})
        self.assertEqual([r['error'] for r in results], ['configuration_invalid', 'credential_missing'])

    def test_api_snapshot_keeps_node_identity_and_never_writes(self):
        session = Mock()
        def response(data):
            result = Mock(status_code=200)
            result.iter_content.return_value = [__import__('json').dumps({'data': data}).encode()]
            return result
        session.get.side_effect = [response([{'node': 'host'}]),
                                   response([{'id': 'lxc/101', 'type': 'lxc', 'mem': 5}]),
                                   response({'cpu': .1, 'memory': {'used': 10}, 'uptime': 12})]
        result = Proxmox('https://host', 'synthetic', session=session).snapshot('primary')
        self.assertTrue(result['available'])
        self.assertEqual(result['nodes'][0]['node'], 'host')
        self.assertIsNone(result['smart'])
        session.post.assert_not_called()

    def test_websocket_mirror_reuses_transport_and_updates_selected_state(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EnvironmentStore(Path(directory) / 'temporary.sqlite')
            transport = Mock()
            transport.registries = AsyncMock(return_value={'entities': [], 'devices': [], 'areas': []})
            transport.states.return_value = [{'entity_id': 'light.desk', 'state': 'on'}]
            stop = threading.Event()
            async def watch(event_stop, callback, *, entities, attempts):
                self.assertEqual(entities, {'light.desk'})
                callback({'entity_id': 'light.desk', 'state': 'off'})
                transport.events_connected = True
                stop.set()
            transport.watch = watch
            try:
                asyncio.run(mirror_home({}, 'synthetic', store, stop, transport))
                self.assertEqual(store.search('desk')[0]['state'], 'off')
                self.assertEqual(store.events()[0]['kind'], 'ha.state_changed')
                self.assertNotIn('state', store.events()[0])
            finally:
                store.close()

    def test_registry_alias_room_events_staleness_and_ambiguity(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EnvironmentStore(Path(directory) / 'temporary.sqlite')
            try:
                states = [{'entity_id': 'light.desk', 'state': 'on', 'attributes': {'friendly_name': 'Lámpara'}}]
                store.snapshot(states, [{'entity_id': 'light.desk', 'device_id': 'd', 'aliases': ['lectura']}],
                               [{'id': 'd', 'area_id': 'room'}], [{'area_id': 'room', 'name': 'Habitación'}])
                self.assertEqual(store.search('lectura habitación')[0]['state'], 'on')
                store.state_changed({'data': {'entity_id': 'light.desk', 'new_state': {'state': 'off'}}})
                self.assertEqual(store.search('lectura')[0]['state'], 'off')
                self.assertEqual(store.search('" OR *'), [])
                home = HomeAssistant('https://home', 'synthetic')
                candidate = store.search('lectura')
                self.assertFalse(home.prepare_action(candidate, 'turn_off', {'light.desk': ['turn_off']})['executed'])
                with self.assertRaises(ValueError):
                    home.prepare_action(candidate * 2, 'turn_off', {})
                with self.assertRaises(PermissionError):
                    home.prepare_action(candidate, 'turn_on', {})
                store.db.execute('UPDATE karen_ha_entities SET updated=0')
                with self.assertRaises(ValueError):
                    home.prepare_action(store.search('lectura'), 'turn_off', {'light.desk': ['turn_off']})
                store.snapshot([])
                self.assertEqual(store.search('lectura'), [])
            finally:
                store.close()

    def test_alerts_are_persistent_deduplicated_and_cooled_down(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'temporary.sqlite'
            store = EnvironmentStore(path)
            self.assertFalse(store.alert('disk', 'info', {'free': 1}, now=0))
            self.assertTrue(store.alert('disk', 'critical', {'free': 1}, now=0))
            store.close()
            store = EnvironmentStore(path)
            self.assertFalse(store.alert('disk', 'critical', {'free': 1}, now=5000))
            self.assertTrue(store.alert('disk', 'critical', {'free': 0}, now=5000))
            store.close()


if __name__ == '__main__':
    unittest.main()
