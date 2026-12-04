"""Exercise the deployed greeting profile and authorized reader, without delivery."""
import argparse
import json
from pathlib import Path
import subprocess

REMOTE = r'''
import subprocess,json,time,uuid,pathlib,urllib.request
started_epoch=int(time.time())
swap_before=int(pathlib.Path('/sys/fs/cgroup/memory.swap.current').read_text())
prefix=['runuser','-u','karen','--','env','HOME=/var/lib/karen','PATH=/opt/karen-node/bin:/opt/karen-openclaw/node_modules/.bin:/usr/bin:/bin','openclaw','agent']
session='greeting-acceptance-'+str(uuid.uuid4())
cases=[('greeting_cold','Buenos días.'),('greeting_continuation','Hola.'),('greeting_continuation_2','Buenas noches.'),('reader_tool','Ejecuta exactamente /opt/karen-tools/bin/karen-read health y responde solo OK si correo y calendario están disponibles.'),('greeting_after_tool','Hola.')]
passed=True
def cpu():
    stats=dict(line.split() for line in pathlib.Path('/sys/fs/cgroup/cpu.stat').read_text().splitlines())
    return int(stats['usage_usec'])/1e6
for name,message in cases:
    start=time.monotonic();cpu_start=cpu()
    p=subprocess.run(prefix+['--session-id',session,'--message',message,'--thinking','off','--timeout','300','--json'],capture_output=True,text=True,timeout=330)
    elapsed=time.monotonic()-start
    try:
        d=json.loads(p.stdout);r=d.get('result',d);meta=r.get('meta',{});texts=[x.get('text','') for x in r.get('payloads',[])]
        correct=p.returncode==0 and bool(''.join(texts).strip()) and (name!='reader_tool' or ''.join(texts).strip()=='OK')
        print(json.dumps({'case':name,'seconds':elapsed,'returncode':p.returncode,'status':d.get('status'),
            'passed':correct,'cgroup_cpu_seconds':cpu()-cpu_start,
            'usage':meta.get('agentMeta',{}).get('usage',{}),'durationMs':meta.get('durationMs')}),flush=True)
        passed=passed and correct
    except ValueError:
        passed=False;print(json.dumps({'case':name,'returncode':p.returncode,'error':'invalid_result'}),flush=True)
with urllib.request.urlopen('http://127.0.0.1:11434/api/ps',timeout=3) as response:
    models=json.load(response)['models']
memory=dict(line.split(':',1) for line in pathlib.Path('/proc/meminfo').read_text().splitlines())
print(json.dumps({'residency':[{'model':m['name'],'size_bytes':m['size'],'vram_bytes':m.get('size_vram')} for m in models],
    'swap_before':swap_before,'swap_after':int(pathlib.Path('/sys/fs/cgroup/memory.swap.current').read_text()),
    'available_bytes':int(memory['MemAvailable'].split()[0])*1024}),flush=True)
logs=subprocess.check_output(['journalctl','-u','karen-inference','--since','@'+str(started_epoch),'-o','cat','--no-pager'],text=True,timeout=5)
traces=[]
for line in logs.splitlines():
    try:
        row=json.loads(line)
        if row.get('schema')==1:traces.append(row)
    except ValueError:pass
print(json.dumps({'proxy_traces':traces,'correlation':'time-window-not-channel-request-id'}),flush=True)
if not passed:raise RuntimeError('Deployed acceptance failed')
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
            raise RuntimeError('Deployed greeting acceptance not completed')


if __name__ == '__main__':
    main()
