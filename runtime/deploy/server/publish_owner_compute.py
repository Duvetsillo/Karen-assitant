"""Review or deploy the owner's persistent auto/GPU/CPU inference selector.

The deployment updates the existing inference proxy and resident relay only.
It does not touch OpenClaw configuration, messages, models or Ollama settings.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess


REMOTE = r'''
import base64,datetime,hashlib,json,os,pathlib,subprocess,sys
sys.path.insert(0,'/opt/karen-tools')
INSTALLER_SCOPE={'__name__':'inference_installer'}
exec(INSTALLER,INSTALLER_SCOPE)
paths={
 'server_inference.py':pathlib.Path('/opt/karen-tools/server_inference.py'),
 'server_inference_proxy.py':pathlib.Path('/opt/karen-tools/server_inference_proxy.py'),
 'compute_mode.py':pathlib.Path('/opt/karen-tools/compute_mode.py'),
 'broker.py':pathlib.Path('/opt/karen-plugins/resident-relay/broker.py'),
 'index.mjs':pathlib.Path('/opt/karen-plugins/resident-relay/index.mjs'),
 'openclaw.plugin.json':pathlib.Path('/opt/karen-plugins/resident-relay/openclaw.plugin.json'),
 'karen-resident-relay.service':pathlib.Path('/etc/systemd/system/karen-resident-relay.service'),
 'karen-inference.service':pathlib.Path('/etc/systemd/system/karen-inference.service')}
backup_root=pathlib.Path('/var/lib/karen/backups').resolve()
if ROLLBACK:
 backup=pathlib.Path(ROLLBACK).resolve()
 assert os.geteuid()==0 and backup.parent==backup_root and backup.name.startswith('owner-compute-mode-'), 'Unexpected rollback backup'
 manifest=json.loads((backup/'manifest.json').read_text())
 for name,path in paths.items():
  expected_hash=manifest['target'][name]
  actual=hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
  assert actual==expected_hash,'Deployed file changed since backup: '+name
 for name,path in paths.items():
  digest=manifest['before'][name]
  if digest is None: path.unlink(missing_ok=True)
  else:
   raw=(backup/name).read_bytes();assert hashlib.sha256(raw).hexdigest()==digest
   INSTALLER_SCOPE['atomic'](path,raw,0o644)
 state=pathlib.Path('/var/lib/karen/owner-compute-mode/compute-mode.json')
 legacy_state=pathlib.Path('/var/lib/karen-resident-relay/compute-mode.json')
 state_backup=backup/'state-before'
 if state_backup.is_file(): INSTALLER_SCOPE['atomic'](state,state_backup.read_bytes(),0o640)
 else: state.unlink(missing_ok=True)
 legacy_backup=backup/'legacy-state-before'
 if legacy_backup.is_file(): INSTALLER_SCOPE['atomic'](legacy_state,legacy_backup.read_bytes(),0o640)
 elif 'legacy_state_before' in manifest: legacy_state.unlink(missing_ok=True)
 subprocess.run(['systemctl','daemon-reload'],check=True,capture_output=True,timeout=20)
 for service in ['karen-resident-relay','karen-inference']:
  subprocess.run(['systemctl','restart',service],check=True,capture_output=True,timeout=30)
 INSTALLER_SCOPE['wait_ready']()
 subprocess.run(['systemctl','restart','karen-assistant'],check=True,capture_output=True,timeout=40)
 print(json.dumps({'restored':True,'backup':str(backup),'ollama_restart':False}))
 raise SystemExit(0)
expected={
 'server_inference.py':'5bb6608741344840b10c94d4c52a9f8cb82128433b32f7c92774d1507b88c756',
 'server_inference_proxy.py':'94de1d4d861569e05c75eb31e756576666479c319b204d62d5f116cbb408675d',
 'broker.py':'e194e8d4f0e052ea26109d40902135b2893fac023ca5633376ca9a4bb1f395bc',
 'index.mjs':'3e6ff84360225df32bfecbb97721b0fea5454a9f169733a5a0819e89c55a6b82',
 'openclaw.plugin.json':'040791dcfc1d89f6cf9d291aa229af784ab990a9720ac5500d27e12cd2d957b3',
 'karen-resident-relay.service':'150e613af1321ba62995ceffddd7b67d64fde495d0ddfc8ade9f416e6c1b7622',
 'karen-inference.service':'f197428babc58c93c425037f804e80922e65f94fcd56b0c2c2fd8ded76b281a0'}
previous={
 'server_inference.py':'76e261746d152d0b983933e41b0d86568098e96c26194a5a2b20d7c4757928d2',
 'server_inference_proxy.py':'906b7d90bc99fc1a0a252588b592b05906d9e61672a115b6d588b964213a65dd',
 'compute_mode.py':'3c796d40afbf406cd807f0d12eb97f3db3f97f3cf52db25720f22251388048af',
 'broker.py':'a992a1a065d6cb5b84c5de8e82b6319999edb9c2af2ae1535f3138b4ad9d26ff',
 'index.mjs':'923564fd3cedd5ba57781ed31d57838bd1d923bfc3cf15e5ee2d1acadb965262',
 'openclaw.plugin.json':'0d9a27ef6f9c790847a4275e761dde7447aebc45dcae4ec6252c21d5774be2d5',
 'karen-resident-relay.service':'2a9ceb6f36916c984d51d4e90e3bb70a35786e7f8db82ced7528decfa2ff44d0',
 'karen-inference.service':'2a9de240c84595bc18f3477b0a15e915e2f9d3c8081101b9ee80a08907a86312'}
approved_live={
 'server_inference_proxy.py':{'4d94338ce5f244f248ec51cc7275fe56bac56ecdff3ebbf7810ff112ca804945'}}
assert os.geteuid()==0 and set(BUNDLE)==set(paths),'Root and exact bundle required'
assert not any(p.is_symlink() for p in paths.values()),'Refusing symlink target'
for name,item in BUNDLE.items():
 raw=base64.b64decode(item['data'],validate=True)
 assert hashlib.sha256(raw).hexdigest()==item['sha256'],'Invalid local bundle hash: '+name
 actual=hashlib.sha256(paths[name].read_bytes()).hexdigest() if paths[name].is_file() else None
 accepted={expected.get(name),previous.get(name),item['sha256']} | approved_live.get(name,set())
 accepted.discard(None)
 assert actual in accepted, 'Installed source differs: '+name
services={name:subprocess.check_output(['systemctl','is-active',name],text=True,timeout=5).strip()
          for name in ['karen-inference','karen-resident-relay','karen-assistant']}
assert all(value=='active' for value in services.values()),'Required existing service is not active'
INSTALLER_SCOPE['require_idle']()
legacy_state=pathlib.Path('/var/lib/karen-resident-relay/compute-mode.json')
state=pathlib.Path('/var/lib/karen/owner-compute-mode/compute-mode.json')
current_mode='auto'
source_state=state if state.is_file() else legacy_state
if source_state.is_file():
 try:
  value=json.loads(source_state.read_text());current_mode=value.get('mode','invalid')
 except Exception: current_mode='invalid'
 assert current_mode in {'auto','gpu','cpu'},'Stored owner mode is invalid; review it before deployment'
report={'reviewed':True,'apply':APPLY,'services':services,'current_mode':current_mode,
        'ollama_restart':False,'gateway_config_change':False,'model_change':False}
if not APPLY:
 print(json.dumps(report));raise SystemExit(0)
backup_root=pathlib.Path('/var/lib/karen/backups')
backup=backup_root/('owner-compute-mode-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
backup.mkdir(mode=0o700,parents=True);backup.chmod(0o700)
before={name:(path.read_bytes() if path.exists() else None) for name,path in paths.items()}
state_before=state.read_bytes() if state.is_file() else None
legacy_before=legacy_state.read_bytes() if legacy_state.is_file() else None
for name,raw in before.items():
 if raw is not None: INSTALLER_SCOPE['atomic'](backup/name,raw,0o600)
if state_before is not None: INSTALLER_SCOPE['atomic'](backup/'state-before',state_before,0o600)
if legacy_before is not None: INSTALLER_SCOPE['atomic'](backup/'legacy-state-before',legacy_before,0o600)
manifest={'before':{name:(hashlib.sha256(raw).hexdigest() if raw is not None else None)
                    for name,raw in before.items()},
          'target':{name:item['sha256'] for name,item in BUNDLE.items()},
          'state_before':hashlib.sha256(state_before).hexdigest() if state_before is not None else None,
          'legacy_state_before':hashlib.sha256(legacy_before).hexdigest() if legacy_before is not None else None}
INSTALLER_SCOPE['atomic'](backup/'manifest.json',json.dumps(manifest).encode(),0o600)
changed=[]
state_dir=state.parent
created_state_dir=not state_dir.exists()
try:
 state_dir.mkdir(mode=0o770,parents=False,exist_ok=True)
 if state_dir.is_symlink() or not state_dir.is_dir(): raise ValueError('Unsafe owner mode directory')
 import pwd,grp
 owner=pwd.getpwnam('karen'); group=grp.getgrnam('karen')
 info=state_dir.stat()
 if created_state_dir:
  os.chown(state_dir,owner.pw_uid,group.gr_gid);os.chmod(state_dir,0o2770)
 else:
  assert info.st_uid==owner.pw_uid and info.st_gid==group.gr_gid and info.st_mode & 0o7777==0o2770, 'Owner mode directory requires review'
 if legacy_before is not None and state_before is None:
  INSTALLER_SCOPE['atomic'](state,legacy_before,0o640,owner.pw_uid,group.gr_gid)
 for name,item in BUNDLE.items():
  raw=base64.b64decode(item['data'],validate=True)
  INSTALLER_SCOPE['atomic'](paths[name],raw,0o644);changed.append(name)
 for unit in (paths['karen-inference.service'],paths['karen-resident-relay.service']):
  subprocess.run(['systemd-analyze','verify',str(unit)],check=True,capture_output=True,timeout=15)
 subprocess.run(['systemctl','daemon-reload'],check=True,capture_output=True,timeout=20)
 subprocess.run(['systemctl','restart','karen-resident-relay'],check=True,capture_output=True,timeout=30)
 subprocess.run(['systemctl','restart','karen-inference'],check=True,capture_output=True,timeout=30)
 INSTALLER_SCOPE['wait_ready']()
 subprocess.run(['systemctl','restart','karen-assistant'],check=True,capture_output=True,timeout=40)
 services={name:subprocess.check_output(['systemctl','is-active',name],text=True,timeout=5).strip()
           for name in ['karen-inference','karen-resident-relay','karen-assistant']}
 assert all(value=='active' for value in services.values()),'Service verification failed'
 report.update(applied=True,backup=str(backup),services=services)
 print(json.dumps(report))
except BaseException:
 for name in changed:
  raw=before[name]
  if raw is None: paths[name].unlink(missing_ok=True)
  else: INSTALLER_SCOPE['atomic'](paths[name],raw,0o644)
 if state_before is None: state.unlink(missing_ok=True)
 else: INSTALLER_SCOPE['atomic'](state,state_before,0o640)
 if legacy_before is None: legacy_state.unlink(missing_ok=True)
 else: INSTALLER_SCOPE['atomic'](legacy_state,legacy_before,0o640)
 subprocess.run(['systemctl','daemon-reload'],capture_output=True,timeout=20)
 for service in ['karen-resident-relay','karen-inference','karen-assistant']:
  subprocess.run(['systemctl','restart',service],capture_output=True,timeout=40)
 print(json.dumps({'applied':False,'rollback_attempted':True,'backup':str(backup)}))
 raise
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--rollback', help='Restore a specific owner-compute backup directory')
    args = parser.parse_args()
    if args.apply and args.rollback:
        parser.error('--rollback cannot be combined with --apply')
    root = Path(__file__).resolve().parents[2]
    files = {
        'server_inference.py': root / 'server_inference.py',
        'server_inference_proxy.py': root / 'server_inference_proxy.py',
        'compute_mode.py': root / 'compute_mode.py',
        'broker.py': root / 'integrations/openclaw-residents/broker.py',
        'index.mjs': root / 'integrations/openclaw-residents/index.mjs',
        'openclaw.plugin.json': root / 'integrations/openclaw-residents/openclaw.plugin.json',
        'karen-resident-relay.service': root / 'integrations/openclaw-residents/karen-resident-relay.service',
        'karen-inference.service': root / 'deploy/server/karen-inference.service'}
    bundle = {name: {'data': base64.b64encode(path.read_bytes()).decode(),
                     'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
              for name, path in files.items()}
    installer = (root / 'deploy/server/install_inference.py').read_text(encoding='utf-8')
    code = ('BUNDLE=' + repr(bundle) + '\nAPPLY=' + repr(args.apply) + '\nROLLBACK=' + repr(args.rollback) +
            '\nINSTALLER=' + repr(installer) + '\n' + REMOTE)
    result = subprocess.run(['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
                             'karen-local', 'pct', 'exec', '101', '--', 'python3', '-B', '-'],
                            input=code, capture_output=True, text=True, encoding='utf-8', timeout=120)
    if result.returncode:
        detail = next((line.strip() for line in reversed(result.stderr.splitlines())
                       if line.strip()), 'remote_preflight_failed')[:240]
        print(json.dumps({'ok': False, 'error': 'owner_compute_deployment_not_completed',
                          'detail': detail}))
        return result.returncode
    print(result.stdout.strip())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
