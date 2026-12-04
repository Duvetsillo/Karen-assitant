"""Temporary isolated Ollama: verify two resident CPU models without restarting production.

Uses existing model files, no pulls or changes to the production service. Stops
only the subprocess it creates. Refuses to start without measured memory headroom.
"""
import argparse
import json
from pathlib import Path
import subprocess

REMOTE = r'''
import json,os,pathlib,pwd,shlex,socket,subprocess,tempfile,time,urllib.request,threading
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def available():
    rows=dict(line.split(':',1) for line in pathlib.Path('/proc/meminfo').read_text().splitlines())
    return int(rows['MemAvailable'].split()[0])*1024
def memory():
    rows=dict(line.split() for line in pathlib.Path('/sys/fs/cgroup/memory.stat').read_text().splitlines())
    return {k:int(rows[k]) for k in ['anon','file','inactive_file']}
production_pid=subprocess.check_output(['systemctl','show','ollama','-p','MainPID','--value'],text=True).strip()
def production_ticks():
    result=subprocess.run(['pgrep','-P',production_pid],capture_output=True,text=True,timeout=3)
    total=0
    for pid in result.stdout.split():
        try:
            fields=(pathlib.Path('/proc')/pid/'stat').read_text().rsplit(')',1)[1].split()
            total+=int(fields[11])+int(fields[12])
        except FileNotFoundError:pass
    return total
first=production_ticks();time.sleep(.5)
if production_ticks()-first>5:
    print(json.dumps({'deferred':True,'reason':'production_cpu_active'}),flush=True)
    raise SystemExit(2)
if available()<14*1024**3:raise RuntimeError('Insufficient headroom for isolated residency benchmark')
settings=dict(v.split('=',1) for v in shlex.split(subprocess.check_output(
    ['systemctl','show','ollama','-p','Environment','--value'],text=True)) if '=' in v)
models=pathlib.Path(settings.get('OLLAMA_MODELS',str(pathlib.Path(pwd.getpwnam('ollama').pw_dir)/'.ollama/models')))
if not models.is_dir():raise RuntimeError('Existing model directory required')
binary=os.readlink('/proc/'+subprocess.check_output(['systemctl','show','ollama','-p','MainPID','--value'],text=True).strip()+'/exe')
with tempfile.TemporaryDirectory(prefix='karen-residency-') as directory:
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url='http://127.0.0.1:'+str(port)
    env={**os.environ,**{k:v for k,v in settings.items() if k.startswith('OLLAMA_')},
        'HOME':directory,'OLLAMA_HOST':'127.0.0.1:'+str(port),
        'OLLAMA_MODELS':str(models),'OLLAMA_NUM_PARALLEL':'1','OLLAMA_MAX_LOADED_MODELS':'2',
        'OLLAMA_CONTEXT_LENGTH':'16384','OLLAMA_KEEP_ALIVE':'-1'}
    log=open(pathlib.Path(directory)/'backend.log','w')
    backend=subprocess.Popen([binary,'serve'],env=env,stdout=log,stderr=log,start_new_session=True)
    stop=threading.Event();contended=threading.Event()
    def monitor():
        previous=production_ticks()
        while not stop.wait(.5):
            current=production_ticks()
            if current-previous>5:
                contended.set()
                backend.terminate()  # Only the subprocess this benchmark created.
                return
            previous=current
    watcher=threading.Thread(target=monitor,daemon=True);watcher.start()
    def call(path,payload=None,timeout=180):
        request=urllib.request.Request(url+path,data=json.dumps(payload).encode() if payload else None,
            headers={'Content-Type':'application/json'})
        with opener.open(request,timeout=timeout) as response:return json.load(response)
    try:
        for attempt in range(100):
            if backend.poll() is not None:raise RuntimeError('Isolated backend exited')
            try:call('/api/version',timeout=1);break
            except OSError:time.sleep(.1)
        else:raise RuntimeError('Backend not ready')
        before=memory()
        swap_before=int(pathlib.Path('/sys/fs/cgroup/memory.swap.current').read_text())
        for model in ['qwen3.5:4b','qwen3.5:9b']:
            if available()<8*1024**3:raise RuntimeError('Memory pressure before second load')
            call('/api/chat',{'model':model,'messages':[{'role':'user','content':'OK'}],
                'stream':False,'think':False,'keep_alive':-1,
                'options':{'num_ctx':16384,'num_thread':4,'num_gpu':0,'num_predict':1}})
        root=pathlib.Path('/var/lib/karen/workspace');parts=[]
        for name in ['AGENTS.md','SOUL.md','IDENTITY.md','USER.md']:
            parts.append(name+'\n'+(root/name).read_text())
        system='\n\n'.join(parts)+'\nEste turno es solo un saludo. No tienes herramientas en este perfil. No afirmes haber consultado fuentes ni ejecutado acciones. Responde en una a tres frases.'
        messages=[{'role':'system','content':system}]
        for index,text in enumerate(['Buenos días.','Hola.','Buenas noches.']):
            messages.append({'role':'user','content':text});start=time.monotonic()
            result=call('/api/chat',{'model':'qwen3.5:4b','messages':messages,'stream':False,
                'think':False,'keep_alive':-1,'options':{'num_ctx':16384,'num_thread':4,'num_gpu':0,'num_predict':128,'temperature':0}})
            reply=result.get('message',{});content=reply.get('content','')
            passed=result.get('done_reason')=='stop' and bool(content.strip()) and len(content)<=700 and not reply.get('tool_calls')
            print(json.dumps({'case':index,'seconds':time.monotonic()-start,'passed':passed,
                'prompt_eval_count':result.get('prompt_eval_count'),'eval_count':result.get('eval_count'),
                'prompt_eval_duration':result.get('prompt_eval_duration'),'eval_duration':result.get('eval_duration')}),flush=True)
            if not passed:raise RuntimeError('Greeting failed surface gate')
            messages.append(reply)
        residents=call('/api/ps')['models']
        report={'dual_resident':{r['name'] for r in residents}=={'qwen3.5:4b','qwen3.5:9b'},
            'model_bytes':sum(r['size'] for r in residents),'available_bytes':available(),
            'memory_before':before,'memory_after':memory(),
            'swap_current':int(pathlib.Path('/sys/fs/cgroup/memory.swap.current').read_text()),
            'swap_before':swap_before,'contention_observed':contended.is_set(),
            'production_restarted':False,'isolated':True}
        print(json.dumps(report),flush=True)
        if (not report['dual_resident'] or report['available_bytes']<4*1024**3 or
                report['contention_observed'] or report['swap_current']-swap_before>64*1024**2):
            raise RuntimeError('Residency acceptance failed')
    finally:
        stop.set();watcher.join(4)
        backend.terminate()
        try:backend.wait(timeout=15)
        except subprocess.TimeoutExpired:backend.kill();backend.wait(timeout=5)
        log.close()
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf-8') as out:
        process = subprocess.Popen(['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
            'karen-local', 'pct', 'exec', '101', '--', 'python3', '-'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8')
        process.stdin.write(REMOTE)
        process.stdin.close()
        for line in process.stdout:
            row = json.loads(line)
            out.write(json.dumps(row) + '\n');out.flush()
            print(json.dumps(row), flush=True)
        process.wait()
        if process.returncode:
            raise RuntimeError('Isolated residency not certified')


if __name__ == '__main__':
    main()
