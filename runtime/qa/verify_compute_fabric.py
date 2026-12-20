"""Live Windows/CT101 pilot over an ephemeral SSH Unix forward, outside production."""
import argparse
from contextlib import contextmanager
import http.client
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time


RUNTIME = Path(__file__).resolve().parents[1]
SSH = ('ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5', 'karen-local')


def relay_script(token, root, wait, fallback, benchmark, cut, staged_proxy):
    sources = {name: (RUNTIME / name).read_text(encoding='utf-8')
               for name in ('windows_compute.py', 'desktop_compute_status.py', 'server_inference.py', 'server_knowledge.py',
                            'server_inference_proxy.py', 'server_neural_events.py')}
    return (f'TOKEN={token!r}\nROOT={root!r}\nWAIT={wait!r}\nFALLBACK={fallback!r}\n'
            f'BENCHMARK={benchmark!r}\nCUT={cut!r}\nSTAGED_PROXY={staged_proxy!r}\nSOURCES={sources!r}\n') + r'''
from pathlib import Path
import json, os, re, secrets, select, socket, socketserver, sys, tempfile, threading, time

for name, source in SOURCES.items():
    (Path(ROOT) / name).write_text(source, encoding='utf-8')
sys.path.insert(0,ROOT)
from desktop_compute_status import poll_compute_status
from windows_compute import WindowsCompute
import http.client

def cpu_fallback():
    credential = Path('/run/credentials/mindspace-guardian.service/proxy-token').read_text().strip()
    client = http.client.HTTPConnection('127.0.0.1',11435,timeout=40)
    started=time.monotonic()
    expected = str(10000 + secrets.randbelow(90000))
    try:
        client.request('POST','/mindspace/chat',json.dumps({
            'agent':'karen','history':[],'text':'Responde solamente con el número ' + expected + '.'}),
            {'Authorization':'Bearer '+credential,'Content-Type':'application/json'})
        response=client.getresponse()
        text=[]; done=False; final={}
        if response.status==200:
            size=0
            for raw in response:
                size+=len(raw)
                if size>65536: break
                frame=json.loads(raw)
                text.append(frame.get('message',{}).get('content',''))
                if frame.get('done') is True:
                    final=frame
                    done=True
                    break
        answer=''.join(text)
        correct=done and bool(re.search(r'(?<!\d)' + expected + r'(?!\d)', answer))
        output_tokens=final.get('eval_count')
        generated=done and bool(answer.strip()) and type(output_tokens) is int and output_tokens>0
        print(json.dumps({'ct101_cpu':generated,'expected_match':correct,'complete':done,
                          'characters':len(answer),'model':final.get('model'),'output_tokens':output_tokens,
                          'seconds':round(time.monotonic()-started,3)}),flush=True)
        return generated
    finally:
        client.close()

def proxy_probe(worker_port):
    from server_inference_proxy import Proxy
    with tempfile.TemporaryDirectory(dir=ROOT) as directory:
        workspace = Path(directory)
        documents = {'AGENTS.md':'Solo texto.', 'SOUL.md':'Responde con calma.',
                     'IDENTITY.md':'Eres Karen.', 'USER.md':'Preferencia de prueba que queda en CT101.'}
        for name, content in documents.items():
            (workspace / name).write_text(content)
        (workspace / 'gpu_token').write_text(TOKEN)
        os.environ.update(KAREN_WINDOWS_COMPUTE='1', CREDENTIALS_DIRECTORY=directory,
                          KAREN_WINDOWS_COMPUTE_PORT=str(worker_port), KAREN_REPLY_CACHE='0')
        with Proxy(('127.0.0.1', 0), TOKEN, True, workspace, 2, {'social', 'conversation'}) as proxy:
            thread = threading.Thread(target=proxy.serve_forever, daemon=True)
            thread.start()
            client = http.client.HTTPConnection('127.0.0.1', proxy.server_port, timeout=50)
            started = time.monotonic()
            try:
                request = {'model':'qwen3.5:9b', 'stream':False, 'messages':[
                    {'role':'system','content':'\n'.join(documents.values())},
                    {'role':'user','content':'Muchas gracias.'}]}
                client.request('POST', '/api/chat', json.dumps(request),
                               {'Authorization':'Bearer '+TOKEN,'Content-Type':'application/json'})
                with client.getresponse() as response:
                    reply = json.loads(response.read(100001)) if response.status == 200 else {}
                    print(json.dumps({'staged_proxy_http':response.status, 'model':reply.get('model'),
                                      'done':reply.get('done'), 'worker_ttft_ms':reply.get('worker_ttft_ms'),
                                      'seconds':round(time.monotonic()-started,3)}),flush=True)
                    return bool(reply.get('done') is True and reply.get('worker_ttft_ms') is not None)
            finally:
                client.close()
                proxy.shutdown()
                thread.join(2)

class Relay(socketserver.BaseRequestHandler):
    def handle(self):
        with socket.socket(socket.AF_UNIX) as worker:
            try:
                worker.connect(ROOT + '/rtx.sock')
                peers = {self.request:worker, worker:self.request}
                until = time.monotonic()+27
                while peers and time.monotonic()<until:
                    for source in select.select(list(peers),[],[],.3)[0]:
                        chunk=source.recv(65536)
                        if not chunk:
                            return
                        peers[source].sendall(chunk)
            except OSError:
                return

with socketserver.ThreadingTCPServer(('127.0.0.1',0),Relay) as gateway:
    gateway.daemon_threads=True
    threading.Thread(target=gateway.serve_forever,daemon=True).start()
    try:
        port=gateway.server_address[1]
        compute=WindowsCompute(TOKEN,port)
        deadline=time.monotonic()+WAIT
        seen=set()
        observed_link=False
        while True:
            status=poll_compute_status(port,TOKEN)
            observed_link=observed_link or status is not None
            key=status['reason'] if status else 'link_unavailable'
            if key not in seen:
                seen.add(key)
                raw={k:v for k,v in status.items() if k!='offer'} if status else None
                print(json.dumps({'ct101_worker':raw}),flush=True)
            if CUT and observed_link and status is None:
                raise SystemExit(6 if FALLBACK and cpu_fallback() else 3)
            if not CUT and status and status['ready']:
                break
            if time.monotonic()>=deadline:
                raise SystemExit(6 if FALLBACK and cpu_fallback() else 3)
            time.sleep(2)
        if STAGED_PROXY:
            raise SystemExit(0 if proxy_probe(port) else 7)
        started=time.monotonic()
        prompt=('Escribe los números del 1 al 45 en orden, separados por espacios, sin explicar nada.'
                if BENCHMARK else 'Responde solamente con el número 42.')
        output=compute.chat([{'role':'user','content':prompt}],
                            {'num_ctx':1024,'num_predict':160 if BENCHMARK else 24})
        duration=time.monotonic()-started
        if output is None:
            print(json.dumps({'gpu_inference':'unconfirmed','seconds':round(duration,3)}),flush=True)
            raise SystemExit(6 if FALLBACK and cpu_fallback() else 4)
        answer=output['message']['content']
        correct=bool(re.search(r'\b45\b',answer)) if BENCHMARK else answer.strip()=='42'
        rate=(output['eval_count']*1e9/output['eval_duration']) if output.get('eval_duration') else None
        print(json.dumps({'gpu_inference':correct,'seconds':round(duration,3),
                          'worker_ttft_ms':output.get('worker_ttft_ms'), 'output_tokens':output.get('eval_count'),
                          'tokens_per_second':round(rate,2) if rate else None}),flush=True)
        raise SystemExit(0 if correct else 5)
    finally:
        gateway.shutdown()
'''


@contextmanager
def reverse_forward(worker_port):
    result = subprocess.check_output([*SSH, 'lxc-info -n 101 -pH && pct exec 101 -- mktemp -d /tmp/karen-rtx-XXXXXXXX'],
                                     timeout=10, text=True)
    match = re.fullmatch(r'([1-9][0-9]*)\s+(/tmp/karen-rtx-[A-Za-z0-9]{8})\s*', result)
    if not match:
        raise RuntimeError('Isolated CT101 directory could not be verified')
    pid, root = match.groups()
    remote = '/proc/' + pid + '/root' + root + '/rtx.sock'
    message = '-R' + remote + ':127.0.0.1:' + str(worker_port)
    try:
        handle = subprocess.Popen([*SSH[:-1], '-N', '-T', '-o', 'ExitOnForwardFailure=yes',
                                   '-o', 'StreamLocalBindUnlink=no', message, SSH[-1]],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            for _ in range(30):
                probe = subprocess.run([*SSH, 'test', '-S', remote], capture_output=True, timeout=6)
                if probe.returncode == 0:
                    # The PVE SSH process created this socket as host root.
                    # The directory owner is CT101's mapped root account.
                    subprocess.run([*SSH, 'chown', '--reference=/proc/' + pid + '/root' + root, remote],
                                   capture_output=True, timeout=8, check=True)
                    break
                if handle.poll() is not None:
                    raise RuntimeError('The private reverse tunnel stopped during startup')
                time.sleep(.2)
            else:
                raise RuntimeError('The CT101 reverse socket was not created')
            yield root,handle
        finally:
            if handle.poll() is None:
                handle.terminate()
            handle.wait(timeout=5)
    finally:
        for name in ('rtx.sock', 'desktop_compute_status.py', 'windows_compute.py', 'server_inference.py',
                     'server_knowledge.py', 'server_inference_proxy.py', 'server_neural_events.py'):
            subprocess.run([*SSH, 'pct', 'exec', '101', '--', 'rm', '-f', root + '/' + name],
                           capture_output=True, timeout=8)
        subprocess.run([*SSH, 'pct', 'exec', '101', '--', 'rmdir', root], capture_output=True, timeout=8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wait', type=int, default=10)
    parser.add_argument('--fallback', action='store_true')
    parser.add_argument('--benchmark', action='store_true')
    parser.add_argument('--staged-proxy', action='store_true', help='Exercise automatic routing through a private CT101 proxy')
    parser.add_argument('--interrupt-game', type=Path, help='Launch this authorized local WRC7 executable during GPU load')
    parser.add_argument('--cut', type=int, help='Close only this disposable tunnel after N seconds')
    args = parser.parse_args()
    if not 0 <= args.wait <= 180:
        parser.error('--wait must be between 0 and 180 seconds')
    if args.cut is not None and not 1 <= args.cut < args.wait:
        parser.error('--cut must occur during the observation window')
    if args.staged_proxy and (args.cut or args.benchmark or args.interrupt_game):
        parser.error('--staged-proxy measures its own inference path')
    if args.interrupt_game and (args.interrupt_game.name.casefold() != 'wrc7.exe' or not args.interrupt_game.is_file()):
        parser.error('--interrupt-game requires the installed WRC7.exe')
    sys.path.insert(0, str(RUNTIME.parent / 'pet/gpu-bridge'))
    from worker import Admission, ThreadingHTTPServer, gpu_metrics, handler, process_names, read_policy

    def model_vram():
        local = http.client.HTTPConnection('127.0.0.1', 11434, timeout=.8)
        try:
            local.request('GET', '/api/ps')
            with local.getresponse() as response:
                if response.status != 200:
                    return None
                data = json.loads(response.read(65536))
            return next((entry['size_vram'] for entry in data['models']
                         if entry.get('name') == 'qwen3.5:4b'), 0)
        except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
            return None
        finally:
            local.close()

    with tempfile.TemporaryDirectory(prefix='karen-rtx-pilot-') as profile:
        policy_dir = Path(profile)
        token = secrets.token_urlsafe(40)
        admission = Admission(policy_dir, read_policy(policy_dir))
        if args.interrupt_game and 'wrc7.exe' in process_names():
            parser.error('WRC7 is already running')
        with ThreadingHTTPServer(('127.0.0.1', 0), handler(admission, token.encode())) as worker:
            thread = threading.Thread(target=worker.serve_forever, kwargs={'poll_interval': .05}, daemon=True)
            thread.start()
            try:
                with reverse_forward(worker.server_port) as (root, tunnel):
                    baseline = gpu_metrics()
                    samples = []
                    game = None
                    game_observed = False
                    game_start_vram = None
                    warm_model = model_vram()
                    client = subprocess.Popen([*SSH, 'pct', 'exec', '101', '--', 'python3', '-B', '-'],
                                              stdin=subprocess.PIPE)
                    if client.stdin is None:
                        raise RuntimeError('CT101 pilot stdin unavailable')
                    try:
                        client.stdin.write(relay_script(token, root, args.wait, args.fallback,
                                                        args.benchmark or bool(args.interrupt_game), args.cut, args.staged_proxy).encode())
                        client.stdin.close()
                        cut_at = time.monotonic() + args.cut if args.cut is not None else None
                        while client.poll() is None:
                            if cut_at is not None and time.monotonic() >= cut_at and tunnel.poll() is None:
                                tunnel.terminate()
                            sample = gpu_metrics()
                            samples.append(sample)
                            if (args.interrupt_game and game is None and warm_model == 0 and
                                    baseline['vram_free_mib'] - sample['vram_free_mib'] > 1200 and
                                    (game_start_vram := model_vram()) and game_start_vram > 0):
                                # This worker starts only with an empty Ollama model list and the caller
                                # has explicitly chosen the installed game as a physical load.
                                game = subprocess.Popen([str(args.interrupt_game.resolve())],
                                                        cwd=args.interrupt_game.resolve().parent)
                                print(json.dumps({'game_started_under_load':True,
                                                  'vram_free_mib':sample['vram_free_mib'],
                                                  'model_vram_mib':game_start_vram//1048576}), flush=True)
                            if game is not None and not game_observed and 'wrc7.exe' in process_names():
                                game_observed = True
                                print(json.dumps({'physical_game_observed':True}),flush=True)
                            time.sleep(.35)
                    finally:
                        if client.poll() is None:
                            client.terminate()
                        client.wait(timeout=5)
                    code = client.returncode
                    time.sleep(.5)
                    final = gpu_metrics()
                    print(json.dumps({'worker_return_code': code,'game_was_running':game_observed,
                                      'model_vram_after_mib': None if (end_model:=model_vram()) is None else end_model//1048576,
                                      'vram_free_mib': {'before': baseline['vram_free_mib'],
                                                        'lowest': min((s['vram_free_mib'] for s in samples),
                                                                      default=baseline['vram_free_mib']),
                                                        'after': final['vram_free_mib']},
                                      'gpu_peak_percent': max((s['gpu_percent'] for s in samples), default=0)}))
                    return code
            finally:
                worker.shutdown()
                thread.join(2)


if __name__ == '__main__':
    raise SystemExit(main())
