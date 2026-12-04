"""Review/install one loopback service. Activation is a separate explicit option.

Run inside CT101 as root with the exact reviewed bundle on stdin. Never changes
Ollama, guests, host settings, channel destinations, cron or tool permissions.
"""
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import urllib.request

FILES = {name: Path('/opt/karen-tools') / name for name in
         ('server_inference.py', 'server_inference_proxy.py')}
FILES['karen-inference.service'] = Path('/etc/systemd/system/karen-inference.service')
CONFIG = Path('/var/lib/karen/.openclaw/openclaw.json')
ENVIRONMENT = Path('/etc/karen-inference.env')
BACKUP_ROOT = Path('/var/lib/karen/backups')


def run(*args):
    subprocess.run(args, check=True, capture_output=True, timeout=30)


def atomic(path, content, mode, uid=0, gid=0):
    staging = path.with_name(path.name + '.inference-new')
    descriptor = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(descriptor, 'wb') as output:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        os.chown(staging, uid, gid)
        os.chmod(staging, mode)
        os.replace(staging, path)
    finally:
        if staging.exists():
            staging.unlink()


def install(bundle, apply=False, activate=False):
    if os.geteuid() != 0 or set(bundle) != set(FILES) or (activate and not apply):
        raise ValueError('Root and exact reviewed bundle required; activation requires apply')
    decoded = {}
    for name, item in bundle.items():
        content = base64.b64decode(item['data'], validate=True)
        if hashlib.sha256(content).hexdigest() != item['sha256']:
            raise ValueError('Bundle hash mismatch')
        decoded[name] = content
    original = CONFIG.read_bytes()
    config = json.loads(original)
    provider = config['models']['providers']['ollama']
    if provider['baseUrl'].rstrip('/') != 'http://127.0.0.1:11434':
        raise ValueError('Unexpected provider endpoint; review before migration')
    if any(path.exists() for path in [*FILES.values(), ENVIRONMENT]):
        raise ValueError('Existing proxy installation requires explicit upgrade review')
    report = {'applied': False, 'activated': False, 'bind': '127.0.0.1:11435',
              'files': {name: item['sha256'] for name, item in bundle.items()},
              'gateway_restart': False, 'model_downloads': False,
              'configuration_sha256': hashlib.sha256(original).hexdigest()}
    if not apply:
        return report
    backup = BACKUP_ROOT / ('inference-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    backup.mkdir(mode=0o700, parents=True)
    backup.chmod(0o700)
    atomic(backup / 'openclaw-before.json', original, 0o600)
    token = secrets.token_urlsafe(40)
    active = False
    try:
        for name, path in FILES.items():
            atomic(path, decoded[name], 0o644)
        atomic(ENVIRONMENT, ('KAREN_INFERENCE_TOKEN=' + token + '\nKAREN_FAST_GREETINGS=0\n').encode(), 0o600)
        run('systemctl', 'daemon-reload')
        run('systemctl', 'enable', '--now', 'karen-inference.service')
        active = True
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        request = urllib.request.Request('http://127.0.0.1:11435/health',
                                        headers={'Authorization': 'Bearer ' + token})
        # systemctl waits for process start, not HTTP readiness.
        import time
        for attempt in range(20):
            try:
                with opener.open(request, timeout=1) as response:
                    if json.load(response).get('ready') is True:
                        break
            except OSError:
                if attempt == 19:
                    raise
                time.sleep(.1)
        else:
            raise RuntimeError('Proxy readiness not confirmed')
        catalog_request = urllib.request.Request('http://127.0.0.1:11435/api/tags',
                                                headers={'Authorization': 'Bearer ' + token})
        with opener.open(catalog_request, timeout=5) as response:
            names = {model['name'] for model in json.load(response).get('models', [])}
            if 'qwen3.5:9b' not in names:
                raise RuntimeError('Established model is unavailable')
        if activate:
            if CONFIG.read_bytes() != original:
                raise RuntimeError('Gateway configuration changed during installation')
            provider['baseUrl'] = 'http://127.0.0.1:11435'
            provider['apiKey'] = token
            config['agents']['defaults']['userTimezone'] = 'America/Santo_Domingo'
            content = (json.dumps(config, indent=2, ensure_ascii=False) + '\n').encode()
            stat = CONFIG.stat()
            atomic(backup / 'active-config.sha256', hashlib.sha256(content).hexdigest().encode(), 0o600)
            atomic(CONFIG, content, stat.st_mode & 0o777, stat.st_uid, stat.st_gid)
            report['activated'] = True
        report['applied'] = True
        report['backup'] = str(backup)
        return report
    except Exception:
        if active:
            run('systemctl', 'disable', '--now', 'karen-inference.service')
        # Config is changed only after readiness and a compare-before-write check.
        # A later acceptance failure needs rollback(), which checks concurrent edits.
        raise


def rollback(backup):
    if os.geteuid() != 0:
        raise ValueError('Root required')
    backup = Path(backup).resolve()
    root = BACKUP_ROOT.resolve()
    if backup.parent != root or not backup.name.startswith('inference-'):
        raise ValueError('Unexpected backup directory')
    expected = (backup / 'active-config.sha256').read_text()
    if hashlib.sha256(CONFIG.read_bytes()).hexdigest() != expected:
        raise ValueError('Gateway configuration has newer edits; do not overwrite')
    original = (backup / 'openclaw-before.json').read_bytes()
    stat = CONFIG.stat()
    atomic(CONFIG, original, stat.st_mode & 0o777, stat.st_uid, stat.st_gid)
    run('systemctl', 'disable', '--now', 'karen-inference.service')
    return {'restored': True, 'gateway_restart': False}


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--activate', action='store_true')
    parser.add_argument('--rollback')
    args = parser.parse_args()
    if args.rollback:
        print(json.dumps(rollback(args.rollback)))
    else:
        print(json.dumps(install(json.load(sys.stdin), args.apply, args.activate)))
