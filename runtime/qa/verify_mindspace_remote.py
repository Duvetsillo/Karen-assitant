"""Synthetic CPU acceptance in CT101, temporary storage only; no installation/delivery.

Uses the existing verified SSH/pct transport. Secrets stay in remote memory.
The gateway sample uses isolated state and disabled channels, not live WhatsApp.
"""
import argparse
import base64
import json
from pathlib import Path
import subprocess


def script(contracts_only=False):
    root = Path(__file__).resolve().parents[1]
    files = {str(path.relative_to(root)).replace('\\', '/'): base64.b64encode(path.read_bytes()).decode()
             for path in (root / 'mindspace').rglob('*')
             if path.is_file() and path.suffix in {'.py', '.json', '.html', '.js', '.css'}}
    for name in ['qa/test_mindspace.py', 'qa/test_mindspace_notes.py', 'deploy/server/mindspace-core.service',
                 'deploy/server/mindspace-guardian.service']:
        files[name] = base64.b64encode((root / name).read_bytes()).decode()
    return 'FILES=' + repr(files) + '\nCONTRACTS=' + repr(contracts_only) + '\n' + r'''
import sys,base64,tempfile,pathlib,threading,secrets,time,json,http.client,uuid,subprocess,os,pwd
sys.path.insert(0,'/opt/karen-tools')
def emit(value): print(json.dumps(value),flush=True)
if CONTRACTS:
    import unittest,io
    with tempfile.TemporaryDirectory(prefix='mindspace-linux-contracts-') as temporary:
        root=pathlib.Path(temporary)
        for name,encoded in FILES.items():
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(base64.b64decode(encoded))
        sys.path.insert(0,str(root));os.chdir(root)
        os.environ['PYTHONPATH']=str(root)+':/opt/karen-tools'
        suite=unittest.defaultTestLoader.discover(str(root/'qa'),pattern='test_mindspace*.py')
        started=time.monotonic();result=unittest.TextTestRunner(stream=io.StringIO()).run(suite)
        emit({'layer':'linux_contracts','tests':result.testsRun,'success':result.wasSuccessful(),
              'seconds':time.monotonic()-started,'failures':[test.id() for test,_ in result.failures+result.errors],
              'transport':'synthetic','production_databases':False})
        units=[str(root/'deploy/server'/name) for name in ['mindspace-core.service','mindspace-guardian.service']]
        verification=subprocess.run(['systemd-analyze','verify',*units],capture_output=True,text=True,timeout=20)
        emit({'layer':'proposed_systemd_units','verify_exit_code':verification.returncode,
              'installed':False,'acl_enforcement_tested':False})
        if not result.wasSuccessful():raise SystemExit(1)
    raise SystemExit(0)
def pids():
    return subprocess.check_output(['systemctl','show','-p','MainPID','--value',
        'karen-assistant','karen-inference','karen-neural','ollama'],text=True).split()
before=pids()
environment=dict(line.split('=',1) for line in pathlib.Path('/etc/karen-inference.env').read_text().splitlines()
    if '=' in line and not line.startswith('#'))
proxy_token=environment['KAREN_INFERENCE_TOKEN'].strip('"')
def health():
    connection=http.client.HTTPConnection('127.0.0.1',11435,timeout=5)
    try:
        connection.request('GET','/health',headers={'Authorization':'Bearer '+proxy_token})
        response=connection.getresponse();assert response.status==200
        result=json.loads(response.read());assert not result['busy'] and result['queue_depth']==0
    finally: connection.close()
health()
metadata=http.client.HTTPConnection('127.0.0.1',11434,timeout=5)
try:
    metadata.request('GET','/api/ps')
    metadata_response=metadata.getresponse();assert metadata_response.status==200
    resident_models_at_start=len(json.loads(metadata_response.read()).get('models',[]))
finally:metadata.close()
with tempfile.TemporaryDirectory(prefix='mindspace-acceptance-') as temporary:
    root=pathlib.Path(temporary)
    for name,encoded in FILES.items():
        path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(base64.b64decode(encoded))
    sys.path.insert(0,str(root))
    from mindspace.bridge import ProxyTextBridge
    from mindspace.guardian import Guardian,serve as guardian_server
    from mindspace.core import Core,GuardianClient,serve as core_server
    identities=[pathlib.Path('/var/lib/karen/workspace')/name for name in ['SOUL.md','IDENTITY.md']]
    bridge=ProxyTextBridge(proxy_token,identities,output_tokens=64)
    prompt='Escribe una frase breve sobre la colaboración entre especialistas.'
    # Identical identity/channel/messages and budgets. Order and cache state are
    # reported; this small sequence is a baseline, not a speedup claim.
    payload={'model':'qwen3.5:9b','messages':[{'role':'system','content':bridge.identity+
        '\nCanal de texto limitado de Mindspace. No tienes herramientas en este canal. No afirmes haber realizado acciones externas.'},
        {'role':'user','content':prompt}],'stream':True,'think':False,
        'options':{'num_predict':64,'num_ctx':8192,'num_thread':4}}
    connection=http.client.HTTPConnection('127.0.0.1',11434,timeout=120)
    started=time.monotonic();first=None;done=False;characters=0
    try:
        connection.request('POST','/api/chat',json.dumps(payload),{'Content-Type':'application/json'})
        response=connection.getresponse();assert response.status==200
        for line in response:
            frame=json.loads(line);content=frame.get('message',{}).get('content','')
            if content and first is None:first=time.monotonic()-started
            characters+=len(content)
            if frame.get('done'):done=True;last=frame
        assert done and characters>0
        emit({'layer':'ollama_direct','sequence':1,'cache':'not_controlled',
            'resident_models_at_start':resident_models_at_start,
            'total_seconds':time.monotonic()-started,'first_token_seconds':first,
            'tokens':last.get('eval_count'),'eval_duration_ns':last.get('eval_duration'),
            'load_duration_ns':last.get('load_duration'),'prompt_tokens':last.get('prompt_eval_count')})
    finally:connection.close()
    health()
    internal=secrets.token_urlsafe(40);web=secrets.token_urlsafe(40)
    guardian=Guardian(root/'audit.sqlite',root/'STOP',{'karen':bridge})
    service=guardian_server(guardian,internal,0)
    thread=threading.Thread(target=service.serve_forever,daemon=True);thread.start()
    core=Core(root/'world.sqlite',GuardianClient(internal,service.server_port))
    webserver=core_server(core,web,0)
    webthread=threading.Thread(target=webserver.serve_forever,daemon=True);webthread.start()
    started=time.monotonic()
    try:
        connection=http.client.HTTPConnection('127.0.0.1',webserver.server_port,timeout=5)
        connection.request('POST','/api/chat',json.dumps({'id':str(uuid.uuid4()),'agent':'karen','text':prompt}),
            {'Content-Type':'application/json','Authorization':'Bearer '+web})
        response=connection.getresponse();assert response.status==202;response.read();connection.close()
        while True:
            rows=core.world.history('karen');state=rows[0]['state']
            if state not in {'queued','running'}:break
            assert time.monotonic()-started<135
            time.sleep(.05)
        assert state=='complete' and rows[0]['answer'].strip()
        emit({'layer':'mindspace_http_guardian_proxy','sequence':2,'cache':'warm_after_direct',
            'observed_total_seconds':time.monotonic()-started,**json.loads(rows[0]['metrics']),
            'identity_files':2,'tools':False,'audit_complete':guardian.audit.recent()[0]['decision']=='complete'})
        # Fail closed and preserve stop across a reconstructed Guardian.
        guardian.stop();assert Guardian(root/'audit.sqlite',root/'STOP').blocked()
        emit({'layer':'recovery','history_persisted':len(core.world.export()['jobs'])==1,
              'stop_persisted':True,'autonomy':False})
    finally:
        webserver.shutdown();webserver.server_close();webthread.join(2);core.close()
        service.shutdown();service.server_close();thread.join(2)
    # Embedded gateway, isolated config/state and no external message transport.
    account=pwd.getpwnam('karen'); isolated=root/'gateway';isolated.mkdir();isolated.chmod(0o700)
    os.chown(root,account.pw_uid,account.pw_gid);os.chown(isolated,account.pw_uid,account.pw_gid)
    config=json.loads(pathlib.Path('/var/lib/karen/.openclaw/openclaw.json').read_text())
    config['channels']={}
    config_path=isolated/'openclaw.json';config_path.write_text(json.dumps(config));config_path.chmod(0o600)
    os.chown(config_path,account.pw_uid,account.pw_gid)
    started=time.monotonic()
    process=subprocess.run(['runuser','-u','karen','--','env','HOME=/var/lib/karen',
        'OPENCLAW_CONFIG_PATH='+str(config_path),'OPENCLAW_STATE_DIR='+str(isolated/'state'),
        'PATH=/opt/karen-node/bin:/opt/karen-openclaw/node_modules/.bin:/usr/bin:/bin',
        'openclaw','agent','--local','--session-id','mindspace-'+str(uuid.uuid4()),
        '--message','Responde únicamente OK.','--thinking','off','--timeout','120','--json'],
        capture_output=True,text=True,timeout=135,cwd='/var/lib/karen')
    try:
        raw=json.loads(process.stdout);result=raw.get('result',raw)
        texts=''.join(item.get('text','') for item in result.get('payloads',[]))
        correct=process.returncode==0 and texts.strip()=='OK'
    except ValueError:correct=False
    emit({'layer':'isolated_embedded_gateway_exact','total_seconds':time.monotonic()-started,
          'correct':correct,'external_delivery':False})
    assert correct
emit({'layer':'production_preservation','same_service_pids':pids()==before,'models_downloaded':False,
      'whatsapp':'not_sent_not_measured','pc_off':'not_physically_verified','installed':False})
assert pids()==before
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--contracts-only', action='store_true', help='Linux temporary contract/unit checks; no inference')
    args = parser.parse_args()
    with args.output.open('x', encoding='utf-8') as out:
        process = subprocess.Popen(['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
                                    'karen-local', 'pct', 'exec', '101', '--', 'python3', '-B', '-'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, encoding='utf-8')
        process.stdin.write(script(args.contracts_only))
        process.stdin.close()
        for line in process.stdout:
            row = json.loads(line)
            out.write(json.dumps(row) + '\n')
            out.flush()
            print(json.dumps(row), flush=True)
        process.wait()
        if process.returncode:
            # Deliberately omit private upstream stderr/configuration in public artifacts.
            print(json.dumps({'ok': False, 'error': 'remote_acceptance_incomplete'}))
            return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
