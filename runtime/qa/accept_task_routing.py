"""Verify automatic 4B, 9B and deterministic routing through the real gateway."""
import argparse
import json
from pathlib import Path
import subprocess

REMOTE = r'''
import subprocess,json,time,uuid,urllib.request,pathlib
epoch=int(time.time());session='task-routing-'+str(uuid.uuid4());passed=True
prefix=['runuser','-u','karen','--','env','HOME=/var/lib/karen','PATH=/opt/karen-node/bin:/opt/karen-openclaw/node_modules/.bin:/usr/bin:/bin','openclaw','agent']
cases=[('summary','Resume este texto en dos frases: El proyecto Faro se entrega el 12 de diciembre a las 10:00. El equipo debe revisar los resultados antes de enviarlos.',['faro','12','10:00']),
       ('translation','Traduce al inglés: La reunión comienza a las 10:00 y dura 30 minutos.',['meeting','10:00','30','minutes']),
       ('reader_tool','Usa la herramienta exec para ejecutar /opt/karen-tools/bin/karen-read health. Primero espera el JSON real; después responde únicamente OK si ok es true.',['ok']),
       ('deterministic','Responde únicamente OK.',['ok'])]
for name,message,required in cases:
    start=time.monotonic()
    p=subprocess.run(prefix+['--session-id',session,'--message',message,'--thinking','off','--timeout','300','--json'],capture_output=True,text=True,timeout=330)
    d=json.loads(p.stdout);r=d.get('result',d);meta=r.get('meta',{});text=''.join(x.get('text','') for x in r.get('payloads',[]))
    okay=p.returncode==0 and all(word in text.casefold() for word in required)
    if name in {'reader_tool','deterministic'}:okay=okay and text.strip()=='OK'
    passed=passed and okay
    print(json.dumps({'case':name,'seconds':time.monotonic()-start,'passed':okay,
        'usage':meta.get('agentMeta',{}).get('usage',{}),'durationMs':meta.get('durationMs')}),flush=True)
logs=subprocess.check_output(['journalctl','-u','karen-inference','--since','@'+str(epoch),'-o','cat','--no-pager'],text=True,timeout=5)
traces=[]
for line in logs.splitlines():
    try:
        row=json.loads(line)
        if row.get('schema')==1:traces.append(row)
    except ValueError:pass
print(json.dumps({'proxy_traces':traces,'correlation':'time-window-not-channel-request-id'}),flush=True)
expected={'evaluated_translation','requires_tools','tool_continuation','exact_acknowledgement'}
summary_verified=any(trace.get('reason')=='evaluated_summary' or (
    trace.get('reason')=='light_profile_fallback' and trace.get('model_calls')==2) for trace in traces)
routing_verified=summary_verified and expected<={trace.get('reason') for trace in traces}
print(json.dumps({'routing_sequence_verified':routing_verified,'required_reasons':sorted(expected),
    'summary_small_or_verified_escalation':summary_verified}),flush=True)
passed=passed and routing_verified
with urllib.request.urlopen('http://127.0.0.1:11434/api/ps',timeout=3) as response:
    print(json.dumps({'resident_models':[{'model':m['name'],'size_bytes':m['size']} for m in json.load(response)['models']]}),flush=True)
if not passed:raise RuntimeError('Automatic task routing acceptance failed')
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
            raise RuntimeError('Gateway task routing acceptance incomplete')


if __name__ == '__main__':
    main()
