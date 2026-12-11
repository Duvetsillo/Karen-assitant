"""QA ONLY: synthetic presence in temporary SQLite, never a product entry point."""
import json
from pathlib import Path
import secrets
import sys
import tempfile
import threading
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mindspace.core import Core,GuardianClient,Handler
from mindspace.guardian import Guardian,serve
from mindspace.http_support import LocalServer


class FixtureCore(Core):
    scenario='idle'
    def snapshot(self):
        data=super().snapshot()
        scenario=self.scenario
        data['qa_fixture']=True
        if scenario in {'individual','group','unrelated'}:
            members=['karen'] if scenario=='individual' else ['karen','aqua']
            for agent in data['agents']:
                if agent['id'] in members:agent['state']='configured'
            data['guardian'].update(configured_adapters=members,active=['job-'+a for a in members])
            data['active_jobs']=[{'id':'job-'+a,'agent':a,'state':'running',
                                  'task_id':'shared' if scenario=='group' else 'job-'+a} for a in members]
            if scenario=='group':
                data['collaborations']=[{'confirmed':True,'state':'running','task_id':'shared',
                                         'agents':members,'job_ids':['job-'+a for a in members]}]
        return data


class FixtureHandler(Handler):
    def do_GET(self):
        if self.path=='/api/snapshot' and self.server.core.scenario=='outage':
            if self.boundary():self.respond(503,{'error':'qa_source_outage'})
            return
        if self.path=='/v4':
            if self.boundary(authenticated=False):
                page=(Path(__file__).parents[1]/'mindspace/web/v4.html').read_text(encoding='utf-8')
                page=page.replace('<main id="workspace" hidden>','<p>QA: datos sintéticos separados; sin agentes reales.</p><main id="workspace" hidden>')
                self.respond(200,page.encode(),'text/html; charset=utf-8')
            return
        super().do_GET()

    def do_POST(self):
        if self.path=='/__qa/shutdown':
            if not self.boundary():return
            self.body();self.respond(200,{'qa_only':True})
            threading.Thread(target=self.server.shutdown,daemon=True).start();return
        if self.path=='/__qa/state':
            if not self.boundary():return
            data=self.body()
            if data not in [{'scenario':name} for name in ['idle','individual','group','unrelated','outage']]:
                self.respond(400,{'error':'unknown_fixture'});return
            self.server.core.scenario=data['scenario'];self.respond(200,{'qa_only':True});return
        super().do_POST()


def main(library=False):
    with tempfile.TemporaryDirectory(prefix='mindspace-v4-QA-') as tmp:
        root=Path(tmp);internal=secrets.token_urlsafe(40);operator=secrets.token_urlsafe(40)
        guardian=Guardian(root/'audit.sqlite',root/'STOP');service=serve(guardian,internal,0)
        thread=threading.Thread(target=service.serve_forever,daemon=True);thread.start()
        core=FixtureCore(root/'world.sqlite',GuardianClient(internal,service.server_port))
        if library:
            from qa.library_fixture import catalogue
            core.library=catalogue(root)
        with LocalServer(('127.0.0.1',0),FixtureHandler,operator) as server:
            server.core=core
            # Only the parent QA runner reads this pipe. Never use in production.
            print(json.dumps({'url':f'http://127.0.0.1:{server.server_port}','token':operator}),flush=True)
            try:server.serve_forever()
            except KeyboardInterrupt:pass
            finally:core.close();service.shutdown();service.server_close();thread.join(2)


if __name__=='__main__':
    import sys
    main(library='--library-fixture' in sys.argv)
