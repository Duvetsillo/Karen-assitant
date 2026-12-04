"""Real CPU thread matrix via SSH. Synthetic text, no delivery or model downloads."""
import argparse
import json
from pathlib import Path
import subprocess


REMOTE = r'''
import json,time,urllib.request,pathlib,hashlib,sys
sys.path.insert(0,'/opt/karen-tools')
sys.path.insert(0,'/opt/karen-tools/deploy/server')
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get(path):
    with opener.open('http://127.0.0.1:11434'+path,timeout=5) as r:return json.load(r)
print(json.dumps({'inventory':get('/api/tags'),'version':get('/api/version'),
    'cpu_max':pathlib.Path('/sys/fs/cgroup/cpu.max').read_text().strip(),
    'cpus':pathlib.Path('/sys/fs/cgroup/cpuset.cpus.effective').read_text().strip()}),flush=True)
for model in ['qwen3.5:4b','qwen3.5:9b']:
    for threads in [4,6,8,8,6,4]:
        # Refuse competing with an interactive request. Sample native CPU too:
        # direct clients can bypass the proxy's queue.
        def ticks():
            return sum(int(p.read_text().rsplit(')',1)[1].split()[11])+
                       int(p.read_text().rsplit(')',1)[1].split()[12])
                       for p in pathlib.Path('/proc').glob('[0-9]*/stat')
                       if p.exists() and p.read_text().split('(',1)[1].split(')',1)[0]=='llama-server')
        deadline=time.monotonic()+600
        while True:
            before=ticks();time.sleep(.5)
            if ticks()-before<=5:break
            if time.monotonic()>deadline:raise TimeoutError('Native inference remains busy')
        payload={'model':model,'messages':[{'role':'user','content':
            'Calcula 17+26 y responde solo el número.'}],
            'stream':True,'think':False,'keep_alive':-1,
            'options':{'num_ctx':16384,'num_thread':threads,'num_gpu':0,'num_predict':16,'temperature':0,'seed':42}}
        resident=any(m['name']==model for m in get('/api/ps')['models'])
        start=time.monotonic();first=None;text='';thinking_chars=0;final={}
        req=urllib.request.Request('http://127.0.0.1:11434/api/chat',data=json.dumps(payload).encode(),
            headers={'Content-Type':'application/json'})
        with opener.open(req,timeout=240) as response:
            for line in response:
                event=json.loads(line);content=event.get('message',{}).get('content','');text+=content
                thinking_chars+=len(event.get('message',{}).get('thinking',''))
                if content and first is None:first=time.monotonic()-start
                if event.get('done'):final=event
        import re
        row={'layer':'ollama','model':model,'threads':threads,'resident_before':resident,
            'seconds':time.monotonic()-start,'ttft_seconds':first,'thinking_chars':thinking_chars,
            'correct':text.strip()=='43',
            'output_sha256':hashlib.sha256(text.encode()).hexdigest(),'done_reason':final.get('done_reason')}
        for key in ['total_duration','load_duration','prompt_eval_duration','eval_duration',
            'prompt_eval_count','prompt_eval_cached_count','eval_count']:row[key]=final.get(key)
        print(json.dumps(row),flush=True)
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
            raise RuntimeError('Remote benchmark failed; inspect stderr privately.')


if __name__ == '__main__':
    main()
