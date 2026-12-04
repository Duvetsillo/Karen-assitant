"""Synthetic CPU benchmark over the existing SSH route; never delivers messages.

No model pull, unload, service restart, private prompt or channel destination.
The first request is cold only when /api/ps reports that model absent.
"""
import argparse
import json
from pathlib import Path
import subprocess


REMOTE = r'''
import json,time,urllib.request,uuid,subprocess,pathlib
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get(path):
    with opener.open('http://127.0.0.1:11434'+path,timeout=5) as r: return json.load(r)
for model in ['qwen3.5:9b','qwen3.5:4b']:
    for run in range(3):
        resident=any(m['name']==model for m in get('/api/ps')['models'])
        payload={'model':model,'messages':[{'role':'user','content':'Responde únicamente OK.'}],
            'stream':True,'think':False,'keep_alive':-1,
            'options':{'num_ctx':16384,'num_thread':4,'num_predict':16,'temperature':0}}
        start=time.monotonic(); first=None; text=''; final={}
        req=urllib.request.Request('http://127.0.0.1:11434/api/chat',data=json.dumps(payload).encode(),
            headers={'Content-Type':'application/json'})
        with opener.open(req,timeout=180) as r:
            for line in r:
                e=json.loads(line); token=e.get('message',{}).get('content',''); text+=token
                if token and first is None: first=time.monotonic()-start
                if e.get('done'): final=e
        row={'layer':'ollama','request_id':str(uuid.uuid4()),'model':model,'run':run,
            'resident_before':resident,'seconds':time.monotonic()-start,'ttft_seconds':first,
            'correct':text.strip()=='OK','done_reason':final.get('done_reason')}
        for key in ['total_duration','load_duration','prompt_eval_duration','eval_duration',
                    'prompt_eval_count','eval_count']: row[key]=final.get(key)
        print(json.dumps(row),flush=True)
if GATEWAY:
    session='benchmark-'+str(uuid.uuid4())
    for run in range(2):
        start=time.monotonic()
        p=subprocess.run(['runuser','-u','karen','--','env','HOME=/var/lib/karen',
            'PATH=/opt/karen-node/bin:/opt/karen-openclaw/node_modules/.bin:/usr/bin:/bin',
            'openclaw','agent','--session-id',session,'--message','Responde únicamente OK.',
            '--thinking','off','--timeout','300','--json'],capture_output=True,text=True,timeout=330)
        try:
            result=json.loads(p.stdout); meta=result.get('result',{}).get('meta',{})
            # Bootstrap metadata can contain workspace text: export only numeric usage.
            usage=meta.get('agentMeta',{}).get('usage',{})
            texts=[v.get('text','') for v in result.get('result',{}).get('payloads',[])]
            row={'layer':'gateway','run':run,'seconds':time.monotonic()-start,
                'returncode':p.returncode,'status':result.get('status'),'usage':usage,
                'correct':''.join(texts).strip()=='OK','durationMs':meta.get('durationMs')}
        except ValueError: row={'layer':'gateway','run':run,'error':'invalid_result','returncode':p.returncode}
        print(json.dumps(row),flush=True)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--gateway', action='store_true')
    parser.add_argument('--gateway-only', action='store_true', help='Repeat gateway cases without changing model residency')
    args = parser.parse_args()
    # Exclusive creation preserves earlier measurements.
    with args.output.open('x', encoding='utf-8') as out:
        process = subprocess.Popen(['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
                                    'karen-local', 'pct', 'exec', '101', '--', 'python3', '-'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, encoding='utf-8')
        source = REMOTE.replace('if GATEWAY:', f'if {(args.gateway or args.gateway_only)!r}:')
        if args.gateway_only:
            source = source.replace("for model in ['qwen3.5:9b','qwen3.5:4b']:", 'for model in []:')
        process.stdin.write(source)
        process.stdin.close()
        for line in process.stdout:
            row = json.loads(line)
            out.write(json.dumps(row) + '\n')
            out.flush()
            print(json.dumps(row), flush=True)
        process.wait()
        if process.returncode:
            raise RuntimeError('SSH benchmark failed; inspect server privately.')


if __name__ == '__main__':
    main()
