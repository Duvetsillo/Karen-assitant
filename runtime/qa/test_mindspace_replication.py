"""Two independent temporary databases, real local HTTP, synthetic inference only."""
from contextlib import ExitStack
import json
from pathlib import Path
import sqlite3
import tempfile
import time
from types import SimpleNamespace
import unittest
import uuid

from mindspace.core import Core, GuardianClient, serve
from mindspace.desktop import Desktop, Handler, Remote, RemoteFailure
from mindspace.guardian import Guardian, serve as serve_guardian
from mindspace.http_support import LocalServer
from mindspace.replication import Replica, conversation_page
from qa.test_mindspace import FixtureBridge, running, http


class Link:
    def __init__(self, target):
        self.target, self.online, self.lose_ack, self.not_modified = target, True, False, 0

    def request(self, path, data=None, etag=None):
        if not self.online:
            raise RemoteFailure()
        result = self.target.request(path, data, etag)
        if result is None:
            self.not_modified += 1
        if path == '/api/chat' and self.lose_ack:
            self.lose_ack = False
            raise RemoteFailure()
        return result


class ReplicationTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.bridge = FixtureBridge()
        guardian = Guardian(self.root / 'audit.sqlite', self.root / 'STOP',
                            {a: self.bridge for a in ['karen', 'aqua', 'rebecca']})
        service = self.stack.enter_context(running(serve_guardian(guardian, 'i' * 40, 0)))
        self.core = Core(self.root / 'world.sqlite', GuardianClient('i' * 40, service.server_port))
        self.stack.callback(self.core.close)
        server = self.stack.enter_context(running(serve(self.core, 's' * 40, 0)))
        self.link = Link(Remote('s' * 40, server.server_port))
        folder = self.root / 'pc'
        folder.mkdir()
        self.desktop = Desktop(folder, self.link)
        self.stack.callback(self.desktop.close)

    def job(self, agent='karen', text='Synthetic offline message'):
        return {'id': str(uuid.uuid4()), 'agent': agent, 'text': text}

    def wait_complete(self, agent):
        until = time.monotonic() + 3
        while time.monotonic() < until:
            rows = self.core.world.history(agent)
            if rows and rows[-1]['state'] == 'complete':
                return rows[-1]
            time.sleep(.01)
        self.fail('Synthetic response did not complete')

    def test_offline_outbox_restart_lost_ack_and_duplicate_never_rerun_model(self):
        data = self.job()
        self.link.online = False
        self.desktop.replica.enqueue(data)
        with self.assertRaises(RemoteFailure):
            self.desktop.sync()
        replica = Replica(self.desktop.replica.path)
        self.assertEqual(len(replica.pending()), 1)
        self.assertEqual(self.bridge.calls, 0)
        self.link.online, self.link.lose_ack = True, True
        with self.assertRaises(RemoteFailure):
            self.desktop.sync()
        self.wait_complete('karen')
        self.desktop.sync()
        self.assertEqual(self.bridge.calls, 1)
        self.assertEqual(self.desktop.replica.history('karen')[0]['state'], 'complete')
        self.assertEqual(self.desktop.status()['pending'], 0)
        self.desktop.replica.enqueue(data)
        self.desktop.sync()
        self.assertEqual(self.bridge.calls, 1)
        with self.assertRaises(ValueError):
            self.desktop.replica.enqueue({**data, 'text': 'Different content'})

    def test_paginated_recovery_conditional_reads_and_agent_isolation(self):
        for i in range(27):
            data = self.job('aqua' if i % 2 else 'rebecca', 'Fixture ' + str(i))
            job, _ = self.core.world.submit(data['id'], data['agent'], data['text'])
            self.core.world.update(job['id'], 'complete', 'Synthetic stored answer')
        self.desktop.sync()
        self.assertEqual(sum(len(self.desktop.replica.history(a)) for a in ['aqua', 'rebecca']), 27)
        self.desktop.sync()
        self.assertEqual(self.link.not_modified, 2)
        self.assertEqual(self.desktop.replica.history('karen'), [])
        self.assertEqual(self.bridge.calls, 0)
        self.assertTrue(all(r['agent'] == 'aqua' for r in self.desktop.replica.history('aqua')))

    def test_offline_snapshot_cannot_invent_online_agents_or_running_work(self):
        self.link.online = False
        snapshot = self.desktop.snapshot()
        self.assertEqual(len(snapshot['agents']), 3)
        self.assertFalse(snapshot['guardian']['online'])
        self.assertTrue(all(not a['can_chat'] and a['state'] == 'disconnected' for a in snapshot['agents']))
        self.assertEqual(snapshot['active_jobs'], [])

    def test_cancel_and_stop_do_not_replay_unsent_requests(self):
        data = self.job()
        self.desktop.replica.enqueue(data)
        self.assertTrue(self.desktop.replica.cancel(data['id']))
        other = self.job('rebecca')
        self.desktop.replica.enqueue(other)
        (self.desktop.data / 'STOP').touch()
        self.desktop.replica.cancel_pending()
        self.desktop.sync()
        self.assertEqual(self.bridge.calls, 0)
        self.assertEqual(self.desktop.status()['pending'], 0)

    def test_replica_does_not_overwrite_newer_version_with_delayed_page(self):
        data = self.job()
        row, _ = self.core.world.submit(data['id'], data['agent'], data['text'])
        self.desktop.replica.receive([{**row, 'updated': 2000, 'answer': 'Newer'}])
        self.desktop.replica.receive([{**row, 'updated': 1000, 'answer': 'Old'}])
        self.assertEqual(self.desktop.replica.history('karen')[0]['answer'], 'Newer')
        with self.assertRaises(ValueError):
            self.desktop.replica.receive([{**row, 'agent': 'unknown'}])

    def test_foreign_database_is_not_modified(self):
        path = self.root / 'foreign.sqlite'
        db = sqlite3.connect(path)
        db.execute('CREATE TABLE important(value TEXT)')
        db.commit()
        db.close()
        before = path.read_bytes()
        with self.assertRaises(ValueError):
            Replica(path)
        self.assertEqual(before, path.read_bytes())

    def test_server_page_and_pc_http_remain_authenticated_and_bounded(self):
        for offset, limit in [(-1, 25), (0, 1000)]:
            with self.assertRaises(ValueError):
                conversation_page(self.core.world, offset, limit)
        server = LocalServer(('127.0.0.1', 0), Handler, 'p' * 40)
        server.desktop = self.desktop
        server.core = SimpleNamespace(library=self.desktop.library)
        with running(server):
            self.assertEqual(http(server, '/api/snapshot', 'wrong')[0], 401)
            self.link.online = False
            data = self.job()
            self.assertEqual(http(server, '/api/chat', 'p' * 40, data)[0], 202)
            self.assertEqual(http(server, '/api/permissions', 'p' * 40, {})[0], 403)
            self.assertEqual(self.desktop.status()['pending'], 1)
            self.assertEqual(self.bridge.calls, 0)
        with self.assertRaises(ValueError):
            self.link.target.request('https://example.com/api/chat', {})


if __name__ == '__main__':
    unittest.main()
