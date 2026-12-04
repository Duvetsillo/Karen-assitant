"""Compare installed CPU models on exact greetings with full shared identity.

Uses the existing four trusted workspace files, without logging their contents.
No downloads, tools, delivery, config writes or forced unload. Output text is
not exported because USER.md may contain a private preferred name.
"""
import argparse
import json
from pathlib import Path
import subprocess

REMOTE = r'''
import json,pathlib,time,urllib.request,hashlib
root=pathlib.Path('/var/lib/karen/workspace')
names=['AGENTS.md','SOUL.md','IDENTITY.md','USER.md']
parts=[]
for name in names:
    text=(root/name).read_text()
    if len(text)>20000: raise ValueError('Workspace file exceeds reviewed limit')
    parts.append(name+'\n'+text)
system='\n\n'.join(parts)+'\nEste turno es solo un saludo. No tienes herramientas en este perfil. No afirmes haber consultado fuentes ni ejecutado acciones. Responde en una a tres frases.'
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
for model in ['qwen3.5:4b','qwen3.5:9b']:
    for index,prompt in enumerate(['Buenos días.','Hola.','Buenas noches.']):
        payload={'model':model,'messages':[{'role':'system','content':system},{'role':'user','content':prompt}],
            'stream':True,'think':False,'keep_alive':'5m',
            'options':{'num_ctx':16384,'num_thread':4,'num_gpu':0,'num_predict':128,'temperature':0}}
        started=time.monotonic();first=None;text='';final={}
        req=urllib.request.Request('http://127.0.0.1:11434/api/chat',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
        with opener.open(req,timeout=240) as response:
            for line in response:
                event=json.loads(line);content=event.get('message',{}).get('content','');text+=content
                if content and first is None:first=time.monotonic()-started
                if event.get('done'):final=event
        normalized=text.casefold()
        # Surface gates only; do not call these a general quality benchmark.
        checks={'nonempty':bool(text.strip()),'not_truncated':final.get('done_reason')=='stop',
            'no_tool_calls':not final.get('message',{}).get('tool_calls'),
            'bounded_reply':len(text)<=700,'at_most_one_question':text.count('?')<=1,
            'no_obvious_false_action':not any(s in normalized for s in ['he revisado','he consultado','he encendido','he apagado','i have checked'])}
        row={'model':model,'case':index,'seconds':time.monotonic()-started,'ttft_seconds':first,
             'system_chars':len(system),'output_chars':len(text),'output_sha256':hashlib.sha256(text.encode()).hexdigest(),
             'surface_checks':checks,'passed':all(checks.values())}
        for key in ['load_duration','prompt_eval_duration','eval_duration','prompt_eval_count','eval_count']:row[key]=final.get(key)
        print(json.dumps(row),flush=True)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    passed = True
    with args.output.open('x', encoding='utf-8') as out:
        process = subprocess.Popen(['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
            'karen-local', 'pct', 'exec', '101', '--', 'python3', '-'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding='utf-8')
        process.stdin.write(REMOTE)
        process.stdin.close()
        for line in process.stdout:
            row = json.loads(line)
            passed = passed and row['passed']
            out.write(json.dumps(row) + '\n')
            out.flush()
            print(json.dumps(row), flush=True)
        process.wait()
        return 0 if process.returncode == 0 and passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
