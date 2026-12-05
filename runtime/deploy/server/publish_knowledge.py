"""Reviewed read-only vault/inference upgrade. Default is a dry run.

Requires the installed December 5 baseline, idle admission and native CPU.
Backs up source/environment and restores them on readiness failure. Never
restarts the gateway or Ollama, changes tools, sends messages or pulls models.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess


REMOTE = r'''
import base64,hashlib,json,pathlib,subprocess,os,datetime,sys,time,urllib.request
sys.path.insert(0,'/opt/karen-tools')
from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location('installer','/tmp/knowledge-installer.py')
scope={};exec(INSTALLER,scope)
expected={'server_inference.py':'9b91bb0089e94adc054885a8833ba86adfb188f1e706db1a92c1bf7e4285cc55',
 'server_inference_proxy.py':'d10936bd5680d737fde14cdeb5329b7ff2affdce73f2fb4d0822918137e4e381',
 'server_neural_events.py':'c6a02210ec959caac6bb0a30c5fcf83c5184e295f8aa7a782cbb2b9696c05648'}
root=pathlib.Path('/opt/karen-tools'); env=pathlib.Path('/etc/karen-inference.env')
assert not root.is_symlink() and not env.is_symlink(),'Refusing symlink deployment'
for name in BUNDLE:
 assert not (root/name).is_symlink(),'Refusing symlink module'
knowledge=root/'server_knowledge.py'
if knowledge.exists():
 assert hashlib.sha256(knowledge.read_bytes()).hexdigest() in {
  '6d075b095c3c2f0de118031ef7ac1ea8e00c2563a7db90a5b34613dccd07834e',
  '875ec0394da9f187df97e3d8ed59eb92a1019c0170e53b2edee972d7e283d083',
  BUNDLE['server_knowledge.py']['sha256']},'Installed knowledge source differs'
for name,digest in expected.items():
 actual=hashlib.sha256((root/name).read_bytes()).hexdigest()
 first_deployment={'server_inference.py':'1f3ceb4b9e850bd3a356566b3a55a6af50888c6dfbf7ad02973f408143a83bca',
  'server_inference_proxy.py':'6fc405f03c2a742175fba5b635c453d4869ab443caed5b43d2fc6f75939d57cb',
  'server_neural_events.py':'550611846d4a52cca1024de43ac04547a91eaf92ad6cceb64da508e2f2c428fa'}
 second_deployment={'server_inference.py':'886d420024b0feea04530ce4ce69736d938a45382da3a47ab3d4613e4e832c20',
  'server_inference_proxy.py':'9030d6c95a388b1c89e547d4ab5e905ab9cc3935a8ee67c14adf75bb6a209f67',
  'server_neural_events.py':'550611846d4a52cca1024de43ac04547a91eaf92ad6cceb64da508e2f2c428fa'}
 third_deployment={'server_inference.py':'04b3e4bf72402561a4fdabe984b2ee91253b70860bd04c714ce169a0c5ca475d',
  'server_inference_proxy.py':'07765d3dd1b41a969e8c0061cae8d9c6b1b2457dd4e10c95f5bfb9cc77ced32c',
  'server_neural_events.py':'550611846d4a52cca1024de43ac04547a91eaf92ad6cceb64da508e2f2c428fa'}
 assert actual in {digest,first_deployment[name],second_deployment[name],third_deployment[name],BUNDLE[name]['sha256']},'Installed source differs: '+name
assert pathlib.Path(VAULT).is_dir(),'Synced vault is missing'
scope['require_idle']()
report={'applied':False,'files':{k:v['sha256'] for k,v in BUNDLE.items()},'gateway_restart':False,'ollama_restart':False}
if not APPLY:
 print(json.dumps(report));raise SystemExit()
backup=pathlib.Path('/var/lib/karen/backups')/('knowledge-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
backup.mkdir(mode=0o700,parents=True)
targets={name:root/name for name in BUNDLE}
targets['environment']=env
drop=pathlib.Path('/etc/systemd/system/karen-inference.service.d/knowledge.conf')
targets['knowledge.conf']=drop
before={name:p.read_bytes() if p.exists() else None for name,p in targets.items()}
for name,raw in before.items():
 if raw is not None: scope['atomic'](backup/name,raw,0o600)
data=env.read_text()
data='\n'.join(l for l in data.splitlines() if not l.startswith(('KAREN_LIGHT_PROFILES=','KAREN_VAULT_PATH=','KAREN_VAULT_INDEX=')))+'\n'
data+='KAREN_LIGHT_PROFILES=brief,greeting,rewrite,social,summary,translation,trivial,conversation,knowledge,advanced\n'
data+='KAREN_VAULT_PATH='+VAULT+'\nKAREN_VAULT_INDEX=/var/lib/karen/knowledge/index.sqlite\n'
drop.parent.mkdir(parents=True,exist_ok=True)
index=pathlib.Path('/var/lib/karen/knowledge'); index.mkdir(mode=0o700,exist_ok=True)
import pwd
owner=pwd.getpwnam('karen');os.chown(index,owner.pw_uid,owner.pw_gid)
try:
 for name,item in BUNDLE.items():
  raw=base64.b64decode(item['data'],validate=True)
  assert hashlib.sha256(raw).hexdigest()==item['sha256']
  scope['atomic'](root/name,raw,0o644)
 scope['atomic'](env,data.encode(),0o600)
 scope['atomic'](drop,b'[Service]\nSupplementaryGroups=karen-vault-read\nReadWritePaths=/var/lib/karen/knowledge\nReadOnlyPaths='+VAULT.encode()+b'\n',0o644)
 scope['require_idle']()
 subprocess.run(['systemctl','daemon-reload'],check=True)
 subprocess.run(['systemctl','restart','karen-inference'],check=True)
 scope['wait_ready']()
 report.update(applied=True,backup=str(backup))
 print(json.dumps(report))
except BaseException:
 for name,path in targets.items():
  if before[name] is None: path.unlink(missing_ok=True)
  else: scope['atomic'](path,before[name],0o600 if name=='environment' else 0o644)
 subprocess.run(['systemctl','daemon-reload'],check=True)
 subprocess.run(['systemctl','restart','karen-inference'],check=True)
 raise
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--vault', required=True)
    args = parser.parse_args()
    if not args.vault.startswith('/srv/') or any(c not in '/-_.abcdefghijklmnopqrstuvwxyz0123456789' for c in args.vault):
        parser.error('Use a reviewed /srv/ server vault path')
    root = Path(__file__).resolve().parents[2]
    bundle = {}
    for name in ('server_inference.py','server_inference_proxy.py','server_knowledge.py','server_neural_events.py'):
        data = (root/name).read_bytes()
        bundle[name] = dict(data=base64.b64encode(data).decode(),sha256=hashlib.sha256(data).hexdigest())
    source = 'BUNDLE='+repr(bundle)+'\nAPPLY='+repr(args.apply)+'\nVAULT='+repr(args.vault)+'\n'
    source += 'INSTALLER='+repr((root/'deploy/server/install_inference.py').read_text(encoding='utf-8'))+'\n'+REMOTE
    result = subprocess.run(['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=8','karen-local',
        'pct','exec','101','--','python3','-B','-'],input=source,text=True,encoding='utf-8',capture_output=True,timeout=50)
    if result.returncode:
        print(result.stderr)
    else:
        print(result.stdout)
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
