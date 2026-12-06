"""Deploy the reviewed note broker over existing SSH/pct; private backups on server."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess


REMOTE = r'''
import base64,ctypes,datetime,grp,hashlib,json,os,pathlib,pwd,socket,stat,subprocess,time,urllib.parse,urllib.request,xml.etree.ElementTree as ET
root=pathlib.Path('/opt/karen-note');vault=pathlib.Path('/srv/karen-vault');inbox=vault/'Karen Inbox'
config_path=pathlib.Path('/var/lib/karen/.openclaw/openclaw.json')
sync_path=pathlib.Path('/var/lib/karen-syncthing/config.xml')
assert os.getuid()==0 and pwd.getpwnam('karen').pw_uid==1000
assert vault.is_dir() and not vault.is_symlink()
lib=ctypes.CDLL('libacl.so.1',use_errno=True)
lib.acl_from_text.argtypes=[ctypes.c_char_p];lib.acl_from_text.restype=ctypes.c_void_p
lib.acl_set_file.argtypes=[ctypes.c_char_p,ctypes.c_int,ctypes.c_void_p]
lib.acl_free.argtypes=[ctypes.c_void_p]
key=ET.parse(sync_path).getroot().findtext('gui/apikey')
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def api(route,body=None,method=None):
 req=urllib.request.Request('http://127.0.0.1:8384/rest/'+route,
  data=None if body is None else json.dumps(body).encode(),method=method,
  headers={'X-API-Key':key,'Content-Type':'application/json'})
 with opener.open(req,timeout=10) as response:
  data=response.read();return json.loads(data) if data else None
folders=[f for f in api('config/folders') if f['path']==str(vault)]
assert len(folders)==1
folder=folders[0];status=api('db/status?folder='+urllib.parse.quote(folder['id']))
assert status['state']=='idle' and status.get('needTotalItems',0)==0 and status.get('receiveOnlyTotalItems',0)==0
assert not root.exists(),'Refuse to overwrite an existing deployment'
assert not pathlib.Path('/etc/systemd/system/karen-note-guardian.service').exists(),'Existing service requires review'
assert not inbox.exists(),'Dedicated inbox already exists; review before deployment'
original=json.loads(config_path.read_text());config_stat=config_path.stat()
for name,item in BUNDLE.items():
 data=base64.b64decode(item['data']);assert hashlib.sha256(data).hexdigest()==item['sha256']
if not APPLY:
 print(json.dumps({'reviewed':True,'apply':False,'files':len(BUNDLE),'inbox':'Karen Inbox',
  'sync_type_before':folder['type'],'gateway_restart':False}));raise SystemExit(0)
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
backup=pathlib.Path('/var/lib/karen/backups')/('notes-'+stamp);backup.mkdir(mode=0o700)
import shutil
shutil.copy2(config_path,backup/'openclaw.json');shutil.copy2(sync_path,backup/'syncthing.xml')
(backup/'sync-folder.json').write_text(json.dumps(folder));(backup/'sync-folder.json').chmod(0o600)
def save_config(value):
 temporary=config_path.with_name('openclaw.notes-tmp.json')
 with temporary.open('x') as out:json.dump(value,out);out.flush();os.fsync(out.fileno())
 os.chmod(temporary,stat.S_IMODE(config_stat.st_mode));os.chown(temporary,config_stat.st_uid,config_stat.st_gid)
 os.replace(temporary,config_path)
try:
 try:writer=pwd.getpwnam('karen-note-writer')
 except KeyError:
  subprocess.run(['useradd','--system','--no-create-home','--home-dir','/var/lib/karen-note-writer',
   '--shell','/usr/sbin/nologin','--user-group','karen-note-writer'],check=True)
  writer=pwd.getpwnam('karen-note-writer')
 sync=pwd.getpwnam('karen-syncthing')
 inbox.mkdir(mode=0o750);os.chown(inbox,sync.pw_uid,sync.pw_gid)
 acl=lib.acl_from_text(('u::rwx,u:'+str(writer.pw_uid)+':rwx,g::r-x,m::rwx,o::---').encode())
 assert acl
 try:assert lib.acl_set_file(os.fsencode(inbox),0x8000,acl)==0
 finally:lib.acl_free(acl)
 # Preserve the group on new notes; parent vault remains unchanged/read-only.
 os.chmod(inbox,0o2750 | 0o020)  # ACL mask rwx; owning group ACL remains r-x.
 for name,item in BUNDLE.items():
  target=root/name;target.parent.mkdir(parents=True,exist_ok=True)
  target.write_bytes(base64.b64decode(item['data']));target.chmod(0o644)
 unit=pathlib.Path('/etc/systemd/system/karen-note-guardian.service')
 assert not unit.exists()
 shutil.copy2(root/'karen-note-guardian.service',unit)
 subprocess.run(['systemd-analyze','verify',str(unit)],check=True,capture_output=True)
 subprocess.run(['systemctl','daemon-reload'],check=True)
 subprocess.run(['systemctl','enable','--now','karen-note-guardian'],check=True,capture_output=True)
 assert subprocess.check_output(['systemctl','is-active','karen-note-guardian'],text=True).strip()=='active'
 changed=dict(folder);changed['type']='sendreceive';changed['ignorePerms']=True
 api('config/folders/'+urllib.parse.quote(folder['id']),changed,'PUT')
 config=json.loads(json.dumps(original));plugins=config.setdefault('plugins',{})
 paths=plugins.setdefault('load',{}).setdefault('paths',[]);paths.append(str(root/'plugin'))
 plugins.setdefault('entries',{})['karen-obsidian-notes']={'enabled':True}
 if isinstance(plugins.get('allow'),list):plugins['allow'].append('karen-obsidian-notes')
 allowed=config['tools']['allow'];assert isinstance(allowed,list)
 if 'obsidian_note_propose' not in allowed:allowed.append('obsidian_note_propose')
 save_config(config)
 print(json.dumps({'installed':True,'backup':str(backup),'writer_uid':writer.pw_uid,
  'sync_type':'sendreceive','ignore_permissions':True,'gateway_restart':False,
  'inbox':'Karen Inbox','approval':'root_peer_exact_hash_expiring_single_use'}))
except BaseException:
 save_config(original)
 try:api('config/folders/'+urllib.parse.quote(folder['id']),folder,'PUT')
 except Exception:pass
 subprocess.run(['systemctl','disable','--now','karen-note-guardian'],capture_output=True)
 print(json.dumps({'installed':False,'rollback_attempted':True,'backup':str(backup)}))
 raise
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    runtime=Path(__file__).resolve().parents[2]
    sources={}
    for name in ['__init__.py','notes.py','note_guardian.py','storage.py','registry.py']:
        sources['runtime/mindspace/'+name]=runtime/'mindspace'/name
    sources['runtime/server_knowledge.py']=runtime/'server_knowledge.py'
    for name in ['index.mjs','package.json','openclaw.plugin.json']:
        sources['plugin/'+name]=runtime/'integrations/openclaw-notes'/name
    sources['karen-note-guardian.service']=runtime/'deploy/server/karen-note-guardian.service'
    bundle={name:{'data':base64.b64encode(path.read_bytes()).decode(),
                  'sha256':hashlib.sha256(path.read_bytes()).hexdigest()} for name,path in sources.items()}
    code='BUNDLE='+repr(bundle)+'\nAPPLY='+repr(args.apply)+'\n'+REMOTE
    result=subprocess.run(['ssh','-T','-o','BatchMode=yes','karen-local','pct','exec','101','--','python3','-'],
                          input=code,capture_output=True,text=True,timeout=60)
    if result.returncode:
        # Keep infrastructure exception details private; never print configuration.
        print(json.dumps({'ok':False,'error':'notes_deployment_failed'}))
        return 1
    for line in result.stdout.splitlines():print(json.dumps(json.loads(line)))
    return 0


if __name__=='__main__':raise SystemExit(main())
