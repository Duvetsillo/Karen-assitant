"""Additive calendar broker deployment. No personal events created or gateway restart."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess

REMOTE = r'''
import base64,datetime,hashlib,json,os,pathlib,pwd,shutil,subprocess,tempfile
root=pathlib.Path('/opt/karen-calendar')
config_path=pathlib.Path('/var/lib/karen/.openclaw/openclaw.json')
unit=pathlib.Path('/etc/systemd/system/karen-calendar-guardian.service')
credential=pathlib.Path('/etc/karen/icloud-calendar.cred')
assert os.getuid()==0 and pwd.getpwnam('karen').pw_uid==1000
assert not root.exists() and not unit.exists() and not credential.exists(), 'Existing installation requires review'
for item in BUNDLE.values():
 assert hashlib.sha256(base64.b64decode(item['data'])).hexdigest()==item['sha256']
assert pathlib.Path('/opt/karen-tools/venv/bin/python').is_file()
if not APPLY:
 print(json.dumps({'reviewed':True,'files':len(BUNDLE),'apply':False}));raise SystemExit(0)
backup=pathlib.Path('/var/lib/karen/backups')/('calendar-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
backup.mkdir(mode=0o700);shutil.copy2(config_path,backup/'openclaw.json')
config=json.loads(config_path.read_text());original=config_path.stat()
try:
 try:pwd.getpwnam('karen-calendar-writer')
 except KeyError:
  subprocess.run(['useradd','--system','--no-create-home','--home-dir','/var/lib/karen-calendar-writer',
   '--shell','/usr/sbin/nologin','--user-group','karen-calendar-writer'],check=True)
 # Only iCloud, never Gmail credentials. Plaintext remains in process memory.
 decrypted=subprocess.run(['systemd-creds','decrypt','--name=integrations.json','/etc/karen/integrations.cred','-'],capture_output=True,check=True).stdout
 cloud=json.loads(decrypted)['icloud'];assert set(cloud)>={'account','password'}
 encrypted=subprocess.run(['systemd-creds','encrypt','--name=icloud.json','-',str(credential)],
  input=json.dumps({k:cloud[k] for k in ['account','password']}).encode(),capture_output=True,check=True)
 credential.chmod(0o600);del decrypted,cloud
 for name,item in BUNDLE.items():
  target=root/name;target.parent.mkdir(parents=True,exist_ok=True)
  target.write_bytes(base64.b64decode(item['data']));target.chmod(0o644)
 shutil.copy2(root/'karen-calendar-guardian.service',unit)
 subprocess.run(['systemd-analyze','verify',str(unit)],check=True,capture_output=True)
 subprocess.run(['systemctl','daemon-reload'],check=True)
 subprocess.run(['systemctl','enable','--now','karen-calendar-guardian'],check=True,capture_output=True)
 assert subprocess.check_output(['systemctl','is-active','karen-calendar-guardian'],text=True).strip()=='active'
 plugins=config.setdefault('plugins',{});plugins.setdefault('load',{}).setdefault('paths',[]).append(str(root/'plugin'))
 plugins.setdefault('entries',{})['karen-calendar-approval']={'enabled':True}
 if isinstance(plugins.get('allow'),list):plugins['allow'].append('karen-calendar-approval')
 tools=config['tools']['allow'];assert isinstance(tools,list)
 if 'calendar_event_propose' not in tools:tools.append('calendar_event_propose')
 temporary=config_path.with_name('openclaw.calendar-tmp.json')
 with temporary.open('x') as out:json.dump(config,out);out.flush();os.fsync(out.fileno())
 os.chmod(temporary,original.st_mode & 0o777);os.chown(temporary,original.st_uid,original.st_gid)
 os.replace(temporary,config_path)
 print(json.dumps({'installed':True,'backup':str(backup),'gateway_restart':False,'events_created':0}))
except BaseException:
 shutil.copy2(backup/'openclaw.json',config_path)
 subprocess.run(['systemctl','disable','--now','karen-calendar-guardian'],capture_output=True)
 print(json.dumps({'installed':False,'backup':str(backup),'rollback_attempted':True}));raise
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    runtime=Path(__file__).resolve().parents[2]
    sources={'runtime/mindspace/'+name:runtime/'mindspace'/name for name in
             ['__init__.py','calendar_guardian.py','note_guardian.py','notes.py','storage.py','registry.py']}
    for name in ['server_knowledge.py','icloud_calendar.py']:
        sources['runtime/'+name]=runtime/name
    for name in ['index.mjs','package.json','openclaw.plugin.json']:
        sources['plugin/'+name]=runtime/'integrations/openclaw-calendar'/name
    sources['karen-calendar-guardian.service']=runtime/'deploy/server/karen-calendar-guardian.service'
    bundle={name:{'data':base64.b64encode(path.read_bytes()).decode(),
                  'sha256':hashlib.sha256(path.read_bytes()).hexdigest()} for name,path in sources.items()}
    result=subprocess.run(['ssh','-T','-o','BatchMode=yes','karen-local','pct','exec','101','--','python3','-'],
        input='BUNDLE='+repr(bundle)+'\nAPPLY='+repr(args.apply)+'\n'+REMOTE,text=True,capture_output=True,timeout=60)
    if result.returncode:
        diagnostics=runtime/'.private/calendar-deployment-error.txt'
        diagnostics.parent.mkdir(exist_ok=True)
        diagnostics.write_text(result.stderr,encoding='utf-8')
        if result.stdout.strip():
            print(result.stdout.strip())
        print(json.dumps({'ok':False,'error':'calendar_deployment_failed'}))
        return 1
    print(result.stdout.strip())
    return 0


if __name__=='__main__':
    raise SystemExit(main())
