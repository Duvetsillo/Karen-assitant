"""Compare live gateway and proxy without WhatsApp delivery or private text export."""
import argparse
import json
from pathlib import Path
import subprocess


REMOTE = r'''
import json,time,urllib.request,pathlib,subprocess,uuid,sys
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
token=next(line.split('=',1)[1] for line in pathlib.Path('/etc/karen-inference.env').read_text().splitlines()
    if line.startswith('KAREN_INFERENCE_TOKEN='))
root=pathlib.Path('/var/lib/karen/workspace')
system='\n\n'.join((root/name).read_text() for name in ['AGENTS.md','SOUL.md','IDENTITY.md','USER.md'])
for layer in ['proxy','gateway']:
    session='latency-'+str(uuid.uuid4())
    for index,prompt in enumerate(['Hola.','Hola.','Explica en una frase qué es la fotosíntesis.']):
        started=time.monotonic();first=None;final={};text=''
        if layer=='proxy':
            # Full identity plus long synthetic history reproduces the slow greeting boundary.
            messages=[{'role':'system','content':system}]+[
                {'role':'user' if i%2==0 else 'assistant','content':'Conversación sintética sin datos personales.'}
                for i in range(10)]+[{'role':'user','content':prompt}]
            if index==2:messages=[messages[0],messages[-1]]
            payload={'model':'qwen3.5:9b','messages':messages,'stream':True,'think':False,
                'options':{'num_predict':128,'temperature':0}}
            request=urllib.request.Request('http://127.0.0.1:11435/api/chat',data=json.dumps(payload).encode(),
                headers={'Authorization':'Bearer '+token})
            with opener.open(request,timeout=330) as response:
                request_id=response.headers.get('X-Karen-Request-Id')
                for line in response:
                    event=json.loads(line);chunk=event.get('message',{}).get('content','');text+=chunk
                    if chunk and first is None:first=time.monotonic()-started
                    if event.get('done'):final=event
            metrics={k:final.get(k) for k in ['total_duration','load_duration','prompt_eval_count',
                'prompt_eval_cached_count','prompt_eval_duration','eval_count','eval_duration']}
            metrics['request_id']=request_id
        else:
            process=subprocess.run(['runuser','-u','karen','--','env','HOME=/var/lib/karen',
                'PATH=/opt/karen-node/bin:/opt/karen-openclaw/node_modules/.bin:/usr/bin:/bin',
                'openclaw','agent','--session-id',session,'--message',prompt,'--thinking','off',
                '--timeout','300','--json'],capture_output=True,text=True,timeout=340)
            raw=json.loads(process.stdout);result=raw.get('result',raw)
            text=''.join(p.get('text','') for p in result.get('payloads',[]))
            meta=result.get('meta',{})
            metrics={'returncode':process.returncode,'usage':meta.get('agentMeta',{}).get('usage',{}),
                'gateway_duration_ms':meta.get('durationMs')}
        print(json.dumps({'layer':layer,'case':index,'seconds':time.monotonic()-started,
            'visible_ttft_seconds':first,'nonempty':bool(text.strip()),'output_chars':len(text),
            'greeting_ok':bool(text.strip()) and len(text)<700 if index<2 else None,
            'photosynthesis_surface_ok':any(w in text.casefold() for w in ['luz','solar']) if index==2 else None,
            **metrics}),flush=True)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf-8') as output:
        process = subprocess.Popen(['ssh', '-T', 'karen-local', 'pct', 'exec', '101', '--', 'python3', '-'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8')
        process.stdin.write(REMOTE)
        process.stdin.close()
        for line in process.stdout:
            row = json.loads(line)
            output.write(json.dumps(row) + '\n')
            output.flush()
            print(json.dumps(row), flush=True)
        process.wait()
        if process.returncode:
            raise RuntimeError('Live benchmark failed; inspect server privately.')


if __name__ == '__main__':
    main()
