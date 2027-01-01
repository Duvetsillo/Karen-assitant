"""Connect or disconnect the neural chat in CT101. Without options it only reviews.

It edits the proxy that is really installed, never the copy in this repository.
"""
import argparse
import base64
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ANCHOR = """        request = urllib.request.Request(self.server.pc_ollama_url + '/api/chat', data=body,
"""
HOOK = """        # neural-chat begin: one owner turn may be calculated by the neural chat on the PC.
        if os.path.exists(server_neural_link.SOCKET):
            turns = user_turns(original['messages'])
            linked = server_neural_link.answer(
                json.loads(body), written_text(original['messages'][turns[-1]]['content']) if turns else '', client_cancelled)
            if linked is not None:
                stream = payload.get('stream', True)
                frames = checked_frames(original, server_neural_link.frames(linked, stream))
                trace.model_ttft_ms = round((time.monotonic() - trace.started) * 1000, 3)
                self.gpu_reply_started = True
                print(json.dumps({'kind': 'neural_chat', 'request_id': trace.request_id}), flush=True)
                with trace.stage('send'):
                    if stream:
                        self.send_response(200)
                        self.send_header('Content-Type', 'application/x-ndjson')
                        self.send_header('Cache-Control', 'no-store')
                        self.end_headers()
                        for frame in frames:
                            self.wfile.write((json.dumps(frame, ensure_ascii=False) + '\\n').encode())
                        self.wfile.flush()
                    else:
                        self.respond(200, frames[0])
                self.server.neural.emit(trace.request_id, 'generating', 'qwen3.5:4b')
                return frames[-1], trace.model_ttft_ms
        # neural-chat end
"""
WEB_ANCHOR = """            request = urllib.request.Request(self.server.pc_ollama_url + '/api/chat', data=json.dumps(body).encode(),
"""
WEB_HOOK = """            # neural-chat begin: the same turn, while it reads the web.
            if os.path.exists(server_neural_link.SOCKET):
                turns = user_turns(payload['messages'])
                with self.server.admission.lease(priority=int(self.headers.get('X-Karen-Priority', '0')), timeout=30):
                    linked = server_neural_link.answer(
                        body, written_text(payload['messages'][turns[-1]]['content']) if turns else '', client_cancelled)
                if linked is not None:
                    return linked['message']['content']
            # neural-chat end
"""
IMPORT = 'import server_web_turn\n'
ADDED = IMPORT + 'import server_neural_link\n'


def patched(source):
    source = unpatched(source)
    if source.count(ANCHOR) != 1 or source.count(WEB_ANCHOR) != 1 or source.count(IMPORT) != 1:
        raise ValueError('El proxy instalado cambió: hay que revisar el enlace')
    return source.replace(IMPORT, ADDED).replace(ANCHOR, HOOK + ANCHOR).replace(WEB_ANCHOR, WEB_HOOK + WEB_ANCHOR)


def unpatched(source):
    source = re.sub(r'^ +# neural-chat begin.*?^ +# neural-chat end\n', '', source, flags=re.S | re.M)
    return source.replace(ADDED, IMPORT)


REMOTE = r'''
import base64,hashlib,json,os,pathlib,re,shutil,subprocess,sys,time,urllib.request
new={k:base64.b64decode(v) for k,v in DATA.items()}
proxy=pathlib.Path('/opt/karen-tools/server_inference_proxy.py'); old=proxy.read_bytes()
if hashlib.sha256(old).hexdigest()!=EXPECTED: sys.exit('el proxy cambio mientras tanto')
compile(new['proxy'],'proxy','exec')
def health():
    token=re.search(r'^KAREN_INFERENCE_TOKEN=(.*)$',open('/etc/karen-inference.env').read(),re.M)[1].strip().strip('"')
    r=urllib.request.Request('http://127.0.0.1:11435/health',headers={'Authorization':'Bearer '+token})
    return json.load(urllib.request.urlopen(r,timeout=3))
def put(path,data):
    t=path.with_name(path.name+'.nuevo'); t.write_bytes(data); os.chmod(t,0o644); os.replace(t,path)
def wait():
    for _ in range(40):
        try:
            if health()['ready']: return True
        except OSError: pass
        time.sleep(.5)
def restart():
    for _ in range(60):
        h=health()
        if not h['busy'] and not h['queue_depth']: break
        time.sleep(1)
    else: sys.exit('Karen esta ocupada; no se cambio nada')
    subprocess.run(['systemctl','restart','karen-inference'],check=False)
backup=pathlib.Path('/var/lib/karen/backups/neuronal-'+time.strftime('%Y%m%dT%H%M%S')); backup.mkdir(mode=0o700)
shutil.copy2(proxy,backup)
if 'link' in new:
    put(pathlib.Path('/opt/karen-tools/server_neural_link.py'),new['link'])
    d=pathlib.Path('/opt/karen-plugins/neuronal'); d.mkdir(mode=0o755,exist_ok=True); os.chmod(d,0o755); put(d/'turno.mjs',new['helper'])
if new['proxy']!=old:
    h=health()
    put(proxy,new['proxy'])
    try: restart()
    except BaseException: put(proxy,old); raise
    if not wait():
        put(proxy,old); subprocess.run(['systemctl','restart','karen-inference']); sys.exit('no arranco: restaurado='+str(bool(wait())))
print(json.dumps({'ok':True,'respaldo':str(backup),'sha256':hashlib.sha256(proxy.read_bytes()).hexdigest()}))
'''


def remote(arguments, data=None):
    result = subprocess.run(['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8', 'karen-local', 'pct', 'exec', '101', '--', *arguments],
                            input=data, capture_output=True, timeout=150)
    if result.returncode:
        raise SystemExit('CT101: ' + result.stderr.decode('utf-8', 'replace')[-600:])
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--apply', action='store_true')
    group.add_argument('--remove', action='store_true')
    args = parser.parse_args()
    import hashlib
    old = remote(['cat', '/opt/karen-tools/server_inference_proxy.py'])
    text = old.decode()
    new = unpatched(text) if args.remove else patched(text)
    compile(new, 'proxy', 'exec')
    if not (args.apply or args.remove):
        print(json.dumps({'conectado': '# neural-chat begin' in text, 'al_dia': new == text, 'lineas': len(new.splitlines()) - len(text.splitlines())}))
        return
    data = {'proxy': new.encode()}
    if args.apply:
        data |= {'link': (HERE / 'server_neural_link.py').read_bytes(), 'helper': (HERE / 'turno.mjs').read_bytes()}
    data = {key: base64.b64encode(value.replace(b'\r\n', b'\n')).decode() for key, value in data.items()}
    code = f'DATA={data!r}\nEXPECTED={hashlib.sha256(old).hexdigest()!r}\n' + REMOTE
    print(remote(['python3', '-B', '-'], code.encode()).decode())


if __name__ == '__main__':
    main()
