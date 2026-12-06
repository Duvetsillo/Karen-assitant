"""Explicit synthetic acceptance of live note approval and Windows/server sync.

Creates two clearly marked test notes in Karen Inbox, never changes other notes.
Tokens/configuration stay in memory; no external messages or inference are sent.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET


def remote(code):
    result=subprocess.run(['ssh','-T','-o','BatchMode=yes','karen-local','pct','exec','101','--','python3','-'],
                          input=code,capture_output=True,text=True,timeout=30)
    if result.returncode:
        raise RuntimeError('Live acceptance failed; inspect remote state privately')
    return json.loads(result.stdout)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    with args.output.open('x',encoding='utf-8') as output:
        def emit(value):
            line=json.dumps(value);print(line,flush=True);output.write(line+'\n');output.flush()
        note_id=str(uuid.uuid4())
        content='# MINDSPACE synthetic synchronization test\n\nReported test data, not a personal memory.\n'
        script='NOTE_ID='+repr(note_id)+'\nCONTENT='+repr(content)+'\n'+r'''
import hashlib,json,pathlib,socket,subprocess,time,urllib.request,uuid,xml.etree.ElementTree as ET
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
c=json.loads(pathlib.Path('/var/lib/karen/.openclaw/openclaw.json').read_text())
token=c['gateway']['auth']['token'];assert isinstance(token,str)
def broker(payload):
 with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as client:
  client.settimeout(10);client.connect('/run/karen-notes/broker.sock')
  client.sendall(json.dumps(payload).encode()+b'\n')
  with client.makefile('rb') as reader:return json.loads(reader.readline(100000))
req=urllib.request.Request('http://127.0.0.1:18789/tools/invoke',
 data=json.dumps({'tool':'obsidian_note_propose','args':{'id':NOTE_ID,'content':CONTENT}}).encode(),
 headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
with opener.open(req,timeout=10) as response:invoked=json.load(response)
assert invoked['ok']
result=invoked['result'];proposal=result.get('details')
if not proposal:proposal=json.loads(result['content'][0]['text'])
assert proposal['id']==NOTE_ID and proposal['written'] is False
target=pathlib.Path('/srv/karen-vault/Karen Inbox')/(NOTE_ID+'.md');assert not target.exists()
approval={'operation':'approve','id':NOTE_ID,'fingerprint':proposal['fingerprint']}
client=subprocess.run(['runuser','-u','karen','--','python3','-B','-m','mindspace.note_guardian',
 '--socket','/run/karen-notes/broker.sock','request'],input=json.dumps(approval),
 capture_output=True,text=True,cwd='/opt/karen-note/runtime',timeout=15)
assert client.returncode==0 and json.loads(client.stdout)['ok'] is False
inspected=broker({'operation':'inspect','id':NOTE_ID})
assert inspected['ok'] and inspected['result']['content']==CONTENT
approved=broker(approval);assert approved['ok'] and approved['result']['created']
assert target.read_text()==CONTENT and broker(approval)['ok'] is False
outside='/srv/karen-vault/.note-denied-'+str(uuid.uuid4())
code='import os\np='+repr(outside)+'\ntry:\n fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)\nexcept PermissionError:\n print("denied")\nelse:\n os.close(fd);os.unlink(p);raise SystemExit(2)\n'
denied=subprocess.run(['runuser','-u','karen-note-writer','--','python3','-c',code],capture_output=True,text=True)
assert denied.returncode==0 and denied.stdout.strip()=='denied'
key=ET.parse('/var/lib/karen-syncthing/config.xml').getroot().findtext('gui/apikey')
folders=json.load(opener.open(urllib.request.Request('http://127.0.0.1:8384/rest/config/folders',headers={'X-API-Key':key})))
folder=next(f for f in folders if f['path']=='/srv/karen-vault')
scan=urllib.request.Request('http://127.0.0.1:8384/rest/db/scan?folder='+folder['id'],data=b'',headers={'X-API-Key':key})
opener.open(scan,timeout=10).close()
print(json.dumps({'folder_id':folder['id'],'gateway_tool':True,'agent_self_approval_denied':True,
 'outside_write_denied':True,'single_use':True,'server_note_sha256':hashlib.sha256(target.read_bytes()).hexdigest()}))
'''
        result=remote(script)
        emit({key:value for key,value in result.items() if key!='folder_id'})
        xml=ET.parse(Path(os.environ['LOCALAPPDATA'])/'Syncthing/config.xml').getroot()
        key=xml.findtext('gui/apikey')
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def api(route,post=False):
            req=urllib.request.Request('http://127.0.0.1:8384/rest/'+route,data=b'' if post else None,
                                       headers={'X-API-Key':key})
            with opener.open(req,timeout=10) as response:
                data=response.read();return json.loads(data) if data else None
        folder=next(f for f in api('config/folders') if f['id']==result['folder_id'])
        inbox=Path(folder['path'])/'Karen Inbox';target=inbox/(note_id+'.md')
        deadline=time.monotonic()+45
        while not target.is_file():
            if time.monotonic()>deadline:raise TimeoutError('Server to Windows note not received')
            time.sleep(.5)
        assert hashlib.sha256(target.read_bytes()).hexdigest()==result['server_note_sha256']
        emit({'server_to_obsidian':True,'exact_content':True,'scope':'Karen Inbox'})
        reverse_id=str(uuid.uuid4())
        reverse_content='# MINDSPACE reverse synchronization test\n\nSynthetic user-authored note.\n'
        reverse=inbox/(reverse_id+'.md')
        with reverse.open('x',encoding='utf-8',newline='\n') as handle:handle.write(reverse_content)
        api('db/scan?folder='+urllib.parse.quote(folder['id']),True)
        check='ID='+repr(reverse_id)+'\nEXPECTED='+repr(hashlib.sha256(reverse.read_bytes()).hexdigest())+'\n'+r'''
import hashlib,json,pathlib,time
path=pathlib.Path('/srv/karen-vault/Karen Inbox')/(ID+'.md')
deadline=time.monotonic()+20
while not path.exists():
 if time.monotonic()>deadline:raise RuntimeError('Reverse note not received')
 time.sleep(.5)
assert hashlib.sha256(path.read_bytes()).hexdigest()==EXPECTED
print(json.dumps({'obsidian_to_server':True,'exact_content':True}))
'''
        emit(remote(check))
    return 0


if __name__=='__main__':raise SystemExit(main())
