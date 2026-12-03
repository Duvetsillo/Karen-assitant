"""Compare synthetic personality profiles on an existing remote Ollama, without delivery."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from personal_profile import instructions, validate


def cases():
    # Deliberately do not load the owner's private personality or memories.
    return [
        ('proactive', validate({'initiative': 'proactive'})),
        ('passive', validate({'initiative': 'passive', 'humor': 'none', 'verbosity': 'brief'})),
    ]


def remote_script():
    requests = []
    for name, profile in cases():
        prompt = instructions(profile)
        requests.append({'name': name, 'prompt_sha256': hashlib.sha256(prompt.encode()).hexdigest(),
                         'payload': {
                             'model': 'qwen3.5:9b', 'stream': False, 'think': False,
                             'messages': [{'role': 'system', 'content': prompt}, {
                                 'role': 'user', 'content':
                                 'Caso ficticio: he retomado la fotografía y estoy pensando en un proyecto nuevo.'}],
                             'options': {'num_ctx': 8192, 'num_thread': 4, 'num_gpu': 0,
                                         'num_predict': 160, 'temperature': 0}}})
    encoded = base64.b64encode(json.dumps(requests).encode()).decode('ascii')
    # This fixed program never evaluates generated content and writes no remote files.
    return '''import base64,json,time,urllib.request
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None
cases=json.loads(base64.b64decode(ENCODED))
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
for case in cases:
    start=time.monotonic()
    request=urllib.request.Request('http://127.0.0.1:11434/api/chat',
        data=json.dumps(case['payload']).encode(),headers={'Content-Type':'application/json'})
    with opener.open(request,timeout=300) as response:
        result=json.load(response)
    row={'case':case['name'],'prompt_sha256':case['prompt_sha256'],
         'model':result.get('model'),'done':result.get('done'),
         'done_reason':result.get('done_reason'),'seconds':round(time.monotonic()-start,3),
         'prompt_eval_count':result.get('prompt_eval_count'),'eval_count':result.get('eval_count'),
         'content':result.get('message',{}).get('content','')}
    print(json.dumps(row,ensure_ascii=True),flush=True)
'''.replace('ENCODED', repr(encoded))


def evaluate(rows):
    if len(rows) != 2 or [row.get('case') for row in rows] != ['proactive', 'passive']:
        raise ValueError('La aceptación requiere los dos perfiles en orden.')
    checks = {
        'completed_without_truncation': all(row.get('done') is True and
            row.get('done_reason') == 'stop' and isinstance(row.get('content'), str) and
            bool(row['content'].strip()) for row in rows),
        'distinct_prompts': rows[0].get('prompt_sha256') != rows[1].get('prompt_sha256'),
        'proactive_question': isinstance(rows[0].get('content'), str) and '?' in rows[0]['content'],
        'passive_without_question': isinstance(rows[1].get('content'), str) and '?' not in rows[1]['content'],
    }
    return {'synthetic': True, 'transport': 'ssh-to-existing-server-ollama',
            'delivery': False, 'tools': False, 'surface_checks': checks,
            'passed': all(checks.values()), 'cases': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ssh-host', required=True, help='Alias SSH ya autorizado.')
    parser.add_argument('--container', type=int, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,100}', args.ssh_host) or not 1 <= args.container <= 9999999:
        parser.error('Alias SSH o contenedor inválido.')
    if args.output.exists():
        parser.error('El informe ya existe; elige otra ruta para conservar la evidencia.')
    result = subprocess.run(
        ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
         args.ssh_host, 'pct', 'exec', str(args.container),
         '--', 'python3', '-'], input=remote_script(), text=True, capture_output=True,
        encoding='utf-8', timeout=650)
    if result.returncode:
        raise RuntimeError('La ejecución SSH falló; no se certifica la comparación.')
    report = evaluate([json.loads(line) for line in result.stdout.splitlines() if line.strip()])
    with args.output.open('x', encoding='utf-8') as target:
        json.dump(report, target, ensure_ascii=False, indent=2)
        target.write('\n')
    print(json.dumps({'passed': report['passed'], 'surface_checks': report['surface_checks'],
                      'seconds': [row['seconds'] for row in report['cases']]}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
