"""Real CPU/gateway acceptance over SSH, without channel delivery or model pulls.

Only synthetic prompts, numeric telemetry and citation checks leave CT101.
Real vault excerpts and answers stay on the server. Incremental writes use a
temporary vault. Do not run concurrently with other inference benchmarks.
"""
import argparse
import json
from pathlib import Path
import subprocess


REMOTE = r'''
import json,time,urllib.request,pathlib,sys,subprocess,uuid,tempfile,os,re
sys.path.insert(0,'/opt/karen-tools')
from server_knowledge import VaultIndex
env=dict(line.split('=',1) for line in pathlib.Path('/etc/karen-inference.env').read_text().splitlines() if '=' in line)
token=env['KAREN_INFERENCE_TOKEN']
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
passed=True
def request(port,path,data=None):
 req=urllib.request.Request('http://127.0.0.1:'+str(port)+path,
  data=json.dumps(data).encode() if data is not None else None,
  headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
 return opener.open(req,timeout=300)
def idle():
 with request(11435,'/neural/snapshot?after=0') as r: active=json.load(r)['active']
 if active: raise RuntimeError('User inference active; benchmark deferred')
def emit(row): print(json.dumps(row),flush=True)
if DIRECT:
 for model in ['qwen3.5:2b','qwen3.5:4b','qwen3.5:9b']:
  for threads,keep in [(4,'60s'),(4,'5m'),(6,'5m'),(8,'5m'),(4,'5m')]:
   idle()
   payload={'model':model,'messages':[{'role':'user','content':'Responde solo con el resultado de 2 + 3.'}],
    'stream':True,'think':False,'keep_alive':keep,
    'options':{'num_ctx':4096,'num_thread':threads,'num_predict':24,'temperature':0,'num_gpu':0}}
   started=time.monotonic(); first=None; text=''; final={}; thinking=0
   with request(11434,'/api/chat',payload) as response:
    for raw in response:
     event=json.loads(raw);message=event.get('message',{});content=message.get('content','');text+=content
     thinking+=len(message.get('thinking',''))
     if content and first is None: first=time.monotonic()-started
     if event.get('done'): final=event
   row=dict(layer='ollama',model=model,threads=threads,keep_alive=keep,seconds=time.monotonic()-started,
            ttft_seconds=first,correct=text.strip().strip('.')=='5',thinking_chars=thinking)
   row.update({k:final.get(k) for k in ['load_duration','prompt_eval_count','prompt_eval_cached_count','prompt_eval_duration','eval_count','eval_duration','done_reason']})
   if final.get('eval_duration'):row['tokens_per_second']=final['eval_count']/(final['eval_duration']/1e9)
   emit(row)
   passed=passed and row['correct'] and row['thinking_chars']==0
if GATEWAY:
 cases=[('greeting','Hola'),('arithmetic','¿Cuánto es 2 + 3?'),('trivial','¿Qué significa RAM?'),('social','Gracias'),
 ('conversation','Hoy estoy cansado. Dame un consejo breve para descansar.'),
 ('complex','Analiza dos riesgos de consistencia en una base distribuida y cómo mitigarlos. Responde en tres frases.'),
 ('obsidian','¿Qué habíamos decidido sobre Karen PET?'),
 ('related_notes','¿Qué errores tuvimos configurando Jellyfin y qué solución guardé sobre Proxmox?')]
 for case,text in cases:
  if CASES and case not in CASES:continue
  idle();started=time.monotonic()
  command=['runuser','-u','karen','--','env','HOME=/var/lib/karen',
   'PATH=/opt/karen-node/bin:/opt/karen-openclaw/node_modules/.bin:/usr/bin:/bin',
   'openclaw','agent','--session-id','knowledge-qa-'+uuid.uuid4().hex,'--message',text,
   '--thinking','off','--timeout','300','--json']
  p=subprocess.run(command,capture_output=True,text=True,timeout=330)
  try:
   result=json.loads(p.stdout);data=result.get('result',{});meta=data.get('meta',{})
   answer=''.join(v.get('text','') for v in data.get('payloads',[]))
   emit(dict(layer='gateway',case=case,seconds=time.monotonic()-started,returncode=p.returncode,
     status=result.get('status'),nonempty=bool(answer.strip()),citation='.md' in answer,
     correct=(bool(re.search(r'(?<!\d)5(?!\d)',answer)) if case=='arithmetic' else
              ('memoria' in answer.lower() and 'aleatorio' in answer.lower()) if case=='trivial' else None),
     source_unavailable='no está disponible' in answer.lower(),
     no_evidence='no encontré evidencia' in answer.lower(),
     excerpt_fallback=answer.startswith('No pude elaborar un resumen fiable.'),
     gateway_duration_ms=meta.get('durationMs'),usage=meta.get('agentMeta',{}).get('usage',{})))
  except ValueError:
   emit(dict(layer='gateway',case=case,error='invalid_result',returncode=p.returncode))
   passed=False
  else:
   passed=passed and p.returncode==0 and result.get('status')=='ok' and bool(answer.strip())
   if case in {'obsidian','related_notes'}:
    passed=passed and '.md' in answer and 'no está disponible' not in answer.lower() and 'no encontré evidencia' not in answer.lower()
   if case=='arithmetic':passed=passed and bool(re.search(r'(?<!\d)5(?!\d)',answer))
   if case=='trivial':passed=passed and 'memoria' in answer.lower() and 'aleatorio' in answer.lower()
if INDEX:
 with tempfile.TemporaryDirectory() as temporary:
  root=pathlib.Path(temporary);vault=root/'vault';vault.mkdir();note=vault/'A.md'
  note.write_text('# Proxmox\nSolución: DNS de Jellyfin. [Red](B.md)')
  (vault/'B.md').write_text('# Red\nDecisión: usar AdGuard local.')
  index=VaultIndex(vault,root/'index.sqlite');first=index.refresh()
  start=time.monotonic();rows=index.search('Jellyfin');elapsed=time.monotonic()-start
  linked={r['path'] for r in rows}=={'A.md','B.md'}
  note.write_text('# Nuevo\nZebras sintéticas.');second=index.refresh()
  updated=bool(index.search('Zebras'));note.unlink();third=index.refresh()
  deleted=not index.search('Zebras')
  emit(dict(layer='temporary_index',first=first,second=second,third=third,
    multi_note_link=linked,search_seconds=elapsed,updated=updated,deleted=deleted))
 real=VaultIndex(env['KAREN_VAULT_PATH'],env['KAREN_VAULT_INDEX'])
 with real.connect() as db:count=db.execute('SELECT count(*) FROM notes').fetchone()[0]
 emit(dict(layer='real_index',notes=count,queries=[{'case':name,'sources':len(real.search(query))} for name,query in [
   ('pet','¿Qué habíamos decidido sobre Karen PET?'),('servers','¿Qué estaba haciendo con Proxmox?'),
   ('pending','¿Qué proyectos tengo pendientes?'),('jellyfin','¿Qué errores tuvimos configurando Jellyfin?')]]))
 passed=passed and linked and updated and deleted
raise SystemExit(0 if passed else 1)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--direct',action='store_true')
    parser.add_argument('--gateway',action='store_true')
    parser.add_argument('--index',action='store_true')
    parser.add_argument('--cases',nargs='+',choices=['greeting','arithmetic','trivial','social','conversation','complex','obsidian','related_notes'])
    parser.add_argument('--offline-vault',action='store_true',help='Pause only the CT replica during vault acceptance, restore in finally')
    args = parser.parse_args()
    source = 'DIRECT='+repr(args.direct)+'\nGATEWAY='+repr(args.gateway)+'\nINDEX='+repr(args.index)+'\nCASES='+repr(args.cases)+'\n'+REMOTE
    if args.offline_vault:
        if args.direct or not args.gateway or not args.cases or not set(args.cases)<={'obsidian','related_notes'}:
            parser.error('--offline-vault requires explicit vault-only gateway cases')
        source = '''import json,urllib.request,xml.etree.ElementTree as ET
key=ET.parse('/var/lib/karen-syncthing/config.xml').getroot().findtext('gui/apikey')
url='http://127.0.0.1:8384/rest/config/folders/Obsidian'
def folder(data=None):
 req=urllib.request.Request(url,data=json.dumps(data).encode() if data is not None else None,
  method='PATCH' if data is not None else 'GET',headers={'X-API-Key':key,'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=10) as r:
  body=r.read();return json.loads(body) if body else None
previous=folder()
assert previous['path']=='/srv/karen-vault' and previous['type']=='receiveonly'
folder({'paused':True})
try:
 assert folder()['paused']
 print(json.dumps({'layer':'offline_replica','transport_paused':True}),flush=True)
 exec('''+repr(source)+''')
finally:
 folder({'paused':previous['paused']})
 print(json.dumps({'layer':'offline_replica','restored':folder()['paused']==previous['paused']}),flush=True)
'''
    with args.output.open('x',encoding='utf-8') as output:
        process = subprocess.Popen(['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=8','karen-local',
            'pct','exec','101','--','python3','-'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,text=True,encoding='utf-8')
        process.stdin.write(source)
        process.stdin.close()
        for line in process.stdout:
            row = json.loads(line)
            output.write(json.dumps(row)+'\n')
            output.flush()
            print(json.dumps(row),flush=True)
        process.wait()
        if process.returncode:
            print(process.stderr.read())
        return process.returncode


if __name__ == '__main__':
    raise SystemExit(main())
