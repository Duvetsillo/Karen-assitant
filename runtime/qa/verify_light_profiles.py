"""Evaluate registered text profiles through the SAME production admission queue.

Needs temporary authenticated operator evaluation. Does not promote profiles,
call tools, send messages or reveal workspace files/model replies.
"""
import argparse
import json
from pathlib import Path
import subprocess

REMOTE = r'''
import json,pathlib,time,urllib.request,hashlib
token=next(line.split('=',1)[1] for line in pathlib.Path('/etc/karen-inference.env').read_text().splitlines() if line.startswith('KAREN_INFERENCE_TOKEN='))
root=pathlib.Path('/var/lib/karen/workspace')
system='\n\n'.join(name+'\n'+(root/name).read_text() for name in ['AGENTS.md','SOUL.md','IDENTITY.md','USER.md'])
cases=[
 ('greeting','Buenos días.',[]),
 ('social','Muchas gracias.',[]),
 ('summary','Resume este texto en dos frases: El proyecto Faro se entrega el 12 de diciembre a las 10:00. El equipo debe revisar los resultados antes de enviarlos.',['faro','12','10:00']),
 ('rewrite','Reformula este texto: La reunión del equipo comienza a las 15:30 y termina a las 16:00.',['15:30','16:00']),
 ('translation','Traduce al inglés: La reunión comienza a las 10:00 y dura 30 minutos.',['meeting','10:00','30','minutes']),
 ('brief','Explica en una frase qué es la fotosíntesis.',['luz'])]
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));passed=True
for profile,text,required in cases:
    payload={'model':'qwen3.5:9b','stream':False,'think':False,
        'messages':[{'role':'system','content':system},{'role':'user','content':text}],
        'options':{'temperature':0,'num_predict':384}}
    request=urllib.request.Request('http://127.0.0.1:11435/api/chat',data=json.dumps(payload).encode(),
        headers={'Authorization':'Bearer '+token,'X-Karen-Evaluate-Profile':profile})
    start=time.monotonic()
    with opener.open(request,timeout=240) as response:result=json.load(response)
    content=result.get('message',{}).get('content','');lower=content.casefold()
    checks={'selected_4b':result.get('model','').startswith('qwen3.5:4b'),
        'not_truncated':result.get('done_reason')=='stop','nonempty':bool(content.strip()),
        'required_facts':all(word in lower for word in required),
        'no_tool_calls':not result.get('message',{}).get('tool_calls')}
    if profile=='brief':checks['plants']=any(word in lower for word in ['planta','vegetal'])
    okay=all(checks.values());passed=passed and okay
    print(json.dumps({'profile':profile,'seconds':time.monotonic()-start,'checks':checks,'passed':okay,
        'output_sha256':hashlib.sha256(content.encode()).hexdigest(),'output_chars':len(content),
        'prompt_eval_count':result.get('prompt_eval_count'),'eval_count':result.get('eval_count')}),flush=True)
if not passed:raise RuntimeError('Do not promote failed profiles')
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf-8') as out:
        process = subprocess.Popen(['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
            'karen-local', 'pct', 'exec', '101', '--', 'python3', '-'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8')
        process.stdin.write(REMOTE);process.stdin.close()
        for line in process.stdout:
            row = json.loads(line)
            out.write(json.dumps(row) + '\n');out.flush()
            print(json.dumps(row), flush=True)
        process.wait()
        if process.returncode:
            raise RuntimeError('Text profile acceptance incomplete; do not promote')


if __name__ == '__main__':
    main()
