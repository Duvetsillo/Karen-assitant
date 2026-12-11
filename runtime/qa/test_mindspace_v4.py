"""Read-only visual metadata and route regression; temporary local databases only."""
from pathlib import Path
import tempfile
import unittest
import uuid
from mindspace.core import Core
from qa.test_mindspace import GuardianClient,Guardian,serve_guardian,serve_core,running,http


class VisualMetadataTests(unittest.TestCase):
    def test_snapshot_requires_running_world_job_and_live_guardian_and_has_no_payload(self):
        class Status:
            token='x'*40
            def status(self):
                return {'stopped':False,'configured_adapters':['karen'],'active':self.active,
                        'suspended':[],'audit':[],'autonomy':False,'tools_enabled':False}
        with tempfile.TemporaryDirectory() as tmp:
            guardian=Status();guardian.active=[]
            core=Core(Path(tmp)/'world.sqlite',guardian)
            try:
                job,_=core.world.submit(str(uuid.uuid4()),'karen','private fixture prompt')
                guardian.active=[job['id']]
                self.assertEqual(core.snapshot()['active_jobs'],[])  # queued is not executing
                core.world.update(job['id'],'running','private fixture answer')
                jobs=core.snapshot()['active_jobs']
                self.assertEqual(jobs,[{'id':job['id'],'task_id':job['id'],'agent':'karen','state':'running'}])
                guardian.active=[];self.assertEqual(core.snapshot()['active_jobs'],[])
                guardian.active=[job['id']]
                core.world.cancel(job['id']);self.assertEqual(core.snapshot()['active_jobs'],[])
                self.assertNotIn('collaborations',core.snapshot())
            finally:core.close()

    def test_v4_routes_and_old_view_share_existing_auth_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);internal='i'*40;operator='o'*40
            guardian=Guardian(root/'audit.sqlite',root/'STOP')
            service=serve_guardian(guardian,internal,0)
            with running(service):
                core=Core(root/'world.sqlite',GuardianClient(internal,service.server_port))
                try:
                    with running(serve_core(core,operator,0)) as server:
                        for route in ['/','/v4','/v4.html','/v4.css','/v4.mjs','/v4-world.mjs','/v4-art.mjs','/v4-visuals.mjs',
                                      '/art/residence-v4.png','/art/characters-v4.png','/art/expressions-v4.png']:
                            code,body,headers=http(server,route)
                            self.assertEqual(code,200,route)
                            self.assertNotIn(operator.encode(),body)
                            self.assertIn("script-src 'self'",headers['Content-Security-Policy'])
                        self.assertEqual(http(server,'/api/snapshot')[0],401)
                        self.assertEqual(http(server,'/__qa/state',operator,{})[0],403)
                        self.assertEqual(http(server,'/api/snapshot',operator)[0],200)
                        self.assertEqual(http(server,'/v4',extra={'Origin':'https://evil.test'})[0],403)
                finally:core.close()
