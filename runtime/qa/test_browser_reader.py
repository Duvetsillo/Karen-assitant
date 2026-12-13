"""Kernel identity and requester provenance must both authorize context reads."""
import unittest
from unittest.mock import Mock

from browser_companion.reader import Broker


class BrowserReaderTests(unittest.TestCase):
    def setUp(self):
        self.broker = Broker.__new__(Broker)
        self.broker.policy = {'gateway_uid': 1000, 'requester_hashes': ['a' * 64]}
        self.broker.expected_pid = 243
        self.broker.fetch = Mock(return_value={'sources': []})
        self.request = {'query': 'qué investigué ayer', 'period': '', 'agent': 'main',
                        'channel': 'whatsapp', 'origin': 'direct-operator', 'requester': 'a' * 64}

    def test_direct_authorized_gateway(self):
        self.broker.handle(1000, 243, self.request)
        self.broker.fetch.assert_called_once_with('', 'yesterday')

    def test_other_pid_or_uid_cannot_borrow_gateway_identity(self):
        for uid, pid in [(1000, 244), (1001, 243), (1000, 0)]:
            with self.subTest(uid=uid, pid=pid), self.assertRaises(PermissionError):
                self.broker.handle(uid, pid, self.request)
        self.broker.fetch.assert_not_called()

    def test_other_founders_delegation_and_unknown_requesters_denied(self):
        for field, value in [('agent', 'aqua'), ('agent', 'rebecca'), ('origin', 'delegated'),
                             ('origin', None), ('requester', 'b' * 64), ('channel', 'webchat')]:
            with self.subTest(field=field, value=value), self.assertRaises(PermissionError):
                self.broker.handle(1000, 243, {**self.request, field: value})
        self.broker.fetch.assert_not_called()

    def test_model_cannot_extend_schema_or_period(self):
        with self.assertRaises(PermissionError):
            self.broker.handle(1000, 243, {**self.request, 'url': 'https://example.com'})
        with self.assertRaises(ValueError):
            self.broker.handle(1000, 243, {**self.request, 'query': 'x' * 401})

    def test_root_read_is_admin_not_an_inbound_whatsapp_proof(self):
        self.broker.handle(0, 99, {**self.request, 'query': '"memoria"'})
        self.broker.fetch.assert_called_once_with('memoria', 'recent')


if __name__ == '__main__':
    unittest.main()
