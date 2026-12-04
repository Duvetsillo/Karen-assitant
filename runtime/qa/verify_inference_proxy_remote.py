"""Run the new proxy in memory inside CT101; no installed files/config changes.

Synthetic requests only. A temporary config runs the existing embedded gateway
without delivery, through the temporary authenticated proxy. It is not WhatsApp
or a measurement of the long-lived gateway process.
"""
import argparse
import base64
import json
from pathlib import Path
import subprocess


def script():
    root = Path(__file__).resolve().parents[1]
    sources = {name: base64.b64encode((root / (name + '.py')).read_bytes()).decode()
               for name in ['server_inference', 'server_inference_proxy']}
    return 'SOURCES=' + repr(sources) + '\n' + r'''
import base64,sys,types,threading,json,time,urllib.request,tempfile,pathlib,os,pwd,subprocess,uuid,secrets,re
for name,encoded in SOURCES.items():
    module=types.ModuleType(name);module.__file__='/opt/karen-tools/'+name+'.py';sys.modules[name]=module
    exec(compile(base64.b64decode(encoded),module.__file__,'exec'),module.__dict__)
from server_inference_proxy import Proxy
token=secrets.token_urlsafe(40); proxy=Proxy(('127.0.0.1',0),token)
thread=threading.Thread(target=proxy.serve_forever,daemon=True);thread.start()
url='http://127.0.0.1:'+str(proxy.server_port)
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    all_passed=True
    for run in range(3):
        start=time.monotonic()
        req=urllib.request.Request(url+'/api/chat',data=json.dumps({'model':'qwen3.5:9b',
            'messages':[{'role':'user','content':'Responde únicamente OK.'}],'stream':True}).encode(),
            headers={'Authorization':'Bearer '+token})
        with opener.open(req,timeout=5) as response: result=json.load(response)
        all_passed=all_passed and result['message']['content']=='OK'
        print(json.dumps({'layer':'proxy_deterministic','run':run,'seconds':time.monotonic()-start,
            'correct':result['message']['content']=='OK'}),flush=True)
    start=time.monotonic()
    req=urllib.request.Request(url+'/api/chat',data=json.dumps({'model':'qwen3.5:9b',
        'messages':[{'role':'user','content':'Calcula 17+26 y responde solo el número.'}],
        'stream':True,'think':False,'options':{'num_predict':32}}).encode(),
        headers={'Authorization':'Bearer '+token})
    text='';done=False
    with opener.open(req,timeout=180) as response:
        for line in response:
            event=json.loads(line);text+=event.get('message',{}).get('content','');done=event.get('done',False)
    correct=done and text.strip()=='43';all_passed=all_passed and correct
    print(json.dumps({'layer':'proxy_inference','seconds':time.monotonic()-start,'correct':correct}),flush=True)
    with tempfile.TemporaryDirectory(prefix='karen-proxy-acceptance-') as temporary:
        directory=pathlib.Path(temporary);account=pwd.getpwnam('karen')
        os.chown(directory,account.pw_uid,account.pw_gid)
        config=json.loads(pathlib.Path('/var/lib/karen/.openclaw/openclaw.json').read_text())
        provider=config['models']['providers']['ollama'];provider['baseUrl']=url;provider['apiKey']=token
        config['channels']={}
        path=directory/'openclaw.json';path.write_text(json.dumps(config));path.chmod(0o600)
        os.chown(path,account.pw_uid,account.pw_gid)
        session='proxy-acceptance-'+str(uuid.uuid4())
        for run in range(2):
            start=time.monotonic()
            p=subprocess.run(['runuser','-u','karen','--','env','HOME=/var/lib/karen',
                'OPENCLAW_CONFIG_PATH='+str(path),
                'OPENCLAW_STATE_DIR='+str(directory/'state'),
                'PATH=/opt/karen-node/bin:/opt/karen-openclaw/node_modules/.bin:/usr/bin:/bin',
                'openclaw','agent','--local','--session-id',session,'--message','Responde únicamente OK.',
                '--thinking','off','--timeout','300','--json'],capture_output=True,text=True,timeout=330,
                cwd='/var/lib/karen')
            try:
                raw=json.loads(p.stdout);result=raw.get('result',raw)
                meta=result.get('meta',{});texts=[v.get('text','') for v in result.get('payloads',[])]
                all_passed=all_passed and p.returncode==0 and ''.join(texts).strip()=='OK'
                print(json.dumps({'layer':'embedded_gateway_proxy','run':run,'seconds':time.monotonic()-start,
                    'returncode':p.returncode,'correct':''.join(texts).strip()=='OK',
                    'usage':meta.get('agentMeta',{}).get('usage',{}),
                    'gateway_duration_ms':meta.get('durationMs'),
                    'error': re.sub(r'[A-Za-z0-9_./+-]{40,}', '[redacted]',
                        str(result.get('error','')).replace(token,'[redacted]'))[:500]}),flush=True)
            except ValueError:
                all_passed=False
                print(json.dumps({'layer':'embedded_gateway_proxy','run':run,'returncode':p.returncode,
                                  'error':'invalid_result'}),flush=True)
    if not all_passed: raise RuntimeError('Synthetic acceptance incomplete')
finally:
    proxy.shutdown();proxy.server_close();thread.join(3)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf-8') as out:
        process = subprocess.Popen(['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
            'karen-local', 'pct', 'exec', '101', '--', 'python3', '-'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding='utf-8')
        process.stdin.write(script())
        process.stdin.close()
        for line in process.stdout:
            row = json.loads(line)
            out.write(json.dumps(row) + '\n')
            out.flush()
            print(json.dumps(row), flush=True)
        process.wait()
        if process.returncode:
            raise RuntimeError('Remote acceptance failed; inspect server privately')


if __name__ == '__main__':
    main()
