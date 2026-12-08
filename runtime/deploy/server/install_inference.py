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
import shlex
import subprocess
import sys
import urllib.request

FILES = {name: Path('/opt/karen-tools') / name for name in
         ('server_inference.py', 'server_inference_proxy.py', 'server_neural_events.py')}
FILES['karen-inference.service'] = Path('/etc/systemd/system/karen-inference.service')
CONFIG = Path('/var/lib/karen/.openclaw/openclaw.json')
ENVIRONMENT = Path('/etc/karen-inference.env')
BACKUP_ROOT = Path('/var/lib/karen/backups')
RESIDENCY_OVERRIDE = Path('/etc/systemd/system/ollama.service.d/90-karen-residency.conf')
PREVIOUS_MODULES = {
    'server_inference.py': 'c9c03915143fd58727ded65650aeeb83c857428609befd4cce6c938db92beaa7',
    'server_inference_proxy.py': '20d22d5a784c2c5dc98bd9b760b93110074921ba1999319f8f17a71b811c22c8',
}
MEMORY_SCOPE_MODULES = {
    'server_inference.py': 'ba7a847466ade7df71685aaed61e1aa5f1b52f54871e7727c143d1c57edc329d',
    'server_inference_proxy.py': '9f801a3a00d1d3e964dff54e2e80bc2527d9c020a7f16d3d475f5c9187177c1d',
}
TASK_ROUTING_MODULES = {
    'server_inference.py': 'ba7a847466ade7df71685aaed61e1aa5f1b52f54871e7727c143d1c57edc329d',
    'server_inference_proxy.py': '88e21d7d5825842b9d7320c11be16e44117255228c45b25aff347afca4afba19',
}
EVALUATION_MODULES = {
    'server_inference.py': '919762742a05679268fe99724f46b3ed5d1ac6e17a60bb9720813da778c3b153',
    'server_inference_proxy.py': 'b09e7d26239bef6a24aa1b504b128d33f623cb2bf06e6b01d9e41f210a6064f5',
}
VERIFIED_TASK_MODULES = {
    'server_inference.py': '919762742a05679268fe99724f46b3ed5d1ac6e17a60bb9720813da778c3b153',
    'server_inference_proxy.py': 'dfe58c6f7d2998a606a3255493dcda1172d14793c55de6aa6480e718ff5692cc',
}
NEURAL_MODULES = {
    'server_inference.py': '558bea0407c828756222e9ff0852c12d542a17bd03ded300cbe819b2e9428799',
    'server_inference_proxy.py': 'a081733bbc03acb0cf929b3e301de001f38b08e6fb9e1559edd6fae70e2073bc',
}
LATENCY_MODULES = {
    'server_inference.py': '2fca71bfa835edb8fa19417fec78f56f72b2c24cd757625f37002c9444cf967a',
    'server_inference_proxy.py': '253629dc29604cf8454d69d73629612158989fb6be0d6bc7b0c6b2c025c484e7',
}
ADMISSION_MODULES = {
    'server_inference.py': 'e6dfb6d920972e9b0d1835c6b19086df647da65ee8f11b0b525fd1b6cddac87e',
    'server_inference_proxy.py': '112a9b70cc3c567e6f15db9bb0ea49a45217e96396772b3c51e6bf61cc6c9432',
}


class MaintenanceBusy(RuntimeError):
    """A read-only admission failure; never interrupts an active request."""


def ollama_settings():
    value = subprocess.check_output(['systemctl', 'show', 'ollama', '-p', 'Environment', '--value'],
                                    text=True, timeout=5)
    return dict(item.split('=', 1) for item in shlex.split(value) if '=' in item)


def proxy_health():
    token = next(line.split('=', 1)[1] for line in ENVIRONMENT.read_text().splitlines()
                 if line.startswith('KAREN_INFERENCE_TOKEN='))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request('http://127.0.0.1:11435/health',
                                    headers={'Authorization': 'Bearer ' + token})
    with opener.open(request, timeout=2) as response:
        return json.load(response)


def require_idle():
    """Refuse maintenance during a proxied request or active native CPU decode."""
    import time
    health = proxy_health()
    if health.get('busy') or health.get('queue_depth'):
        raise MaintenanceBusy('Inference is active; defer maintenance')
    main = subprocess.check_output(['systemctl', 'show', 'ollama', '-p', 'MainPID', '--value'],
                                   text=True, timeout=5).strip()
    if not main.isdigit() or int(main) <= 1:
        raise RuntimeError('Ollama process not identified')
    result = subprocess.run(['pgrep', '-P', main], capture_output=True, text=True, timeout=5)
    paths = [Path('/proc') / pid / 'stat' for pid in result.stdout.split() if pid.isdigit()]
    def ticks(path):
        try:
            fields = path.read_text().rsplit(')', 1)[1].split()
            return int(fields[11]) + int(fields[12])
        except FileNotFoundError:
            return 0
    first = {path: ticks(path) for path in paths}
    time.sleep(.5)
    if any(ticks(path) - first[path] > 5 for path in paths):
        raise MaintenanceBusy('Native inference is active; defer maintenance')


def wait_ready():
    import time
    for attempt in range(30):
        try:
            if proxy_health().get('ready'):
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with opener.open('http://127.0.0.1:11434/api/version', timeout=1) as response:
                    json.load(response)
                return
        except OSError:
            pass
        time.sleep(.1)
    raise RuntimeError('Updated services did not become ready')


def upgrade(bundle, apply=False, profiles=None, evaluation=False):
    """One reviewed upgrade; needs explicit authorization to restart Ollama.

    Does not alter gateway configuration, channels, permissions or cron.
    """
    if os.geteuid() != 0 or set(bundle) != set(PREVIOUS_MODULES):
        raise ValueError('Root and exact module upgrade required')
    settings = ollama_settings()
    override = b'[Service]\nEnvironment="OLLAMA_MAX_LOADED_MODELS=2" "OLLAMA_NUM_PARALLEL=1"\n'
    repair = settings.get('OLLAMA_MAX_LOADED_MODELS') == '2'
    if RESIDENCY_OVERRIDE.is_symlink() or (repair and (
            not RESIDENCY_OVERRIDE.exists() or RESIDENCY_OVERRIDE.read_bytes() != override)) or (
            not repair and RESIDENCY_OVERRIDE.exists()):
        raise ValueError('Existing residency override requires review')
    expected = MEMORY_SCOPE_MODULES if repair else PREVIOUS_MODULES
    if repair:
        installed = {name: hashlib.sha256(FILES[name].read_bytes()).hexdigest() for name in bundle}
        target = {name: item['sha256'] for name, item in bundle.items()}
        if installed == TASK_ROUTING_MODULES:
            expected = TASK_ROUTING_MODULES
        elif installed == EVALUATION_MODULES:
            expected = EVALUATION_MODULES
        elif installed == VERIFIED_TASK_MODULES:
            expected = VERIFIED_TASK_MODULES
        elif installed == NEURAL_MODULES:
            expected = NEURAL_MODULES
        elif installed == LATENCY_MODULES:
            expected = LATENCY_MODULES
        elif installed == ADMISSION_MODULES:
            expected = ADMISSION_MODULES
        elif installed == target:
            expected = target
    if settings.get('OLLAMA_MAX_LOADED_MODELS') not in {'1', '2'} or settings.get('OLLAMA_NUM_PARALLEL') != '1':
        raise ValueError('Unexpected production residency/concurrency settings')
    decoded = {}
    for name, item in bundle.items():
        if hashlib.sha256(FILES[name].read_bytes()).hexdigest() != expected[name]:
            raise ValueError('Installed source has changed')
        content = base64.b64decode(item['data'], validate=True)
        if hashlib.sha256(content).hexdigest() != item['sha256']:
            raise ValueError('Upgrade hash mismatch')
        decoded[name] = content
    old_environment = ENVIRONMENT.read_bytes()
    previous_environment = dict(line.split('=', 1) for line in old_environment.decode().splitlines() if '=' in line)
    profiles = sorted(set(profiles or previous_environment.get('KAREN_LIGHT_PROFILES', 'greeting').split(',')))
    if not set(profiles) <= {'greeting', 'social', 'summary', 'rewrite', 'translation', 'brief'}:
        raise ValueError('Unreviewed task profile')
    lines = [line for line in old_environment.decode().splitlines()
             if not line.startswith(('KAREN_FAST_GREETINGS=', 'KAREN_MODEL_RESIDENCY_LIMIT=',
                                     'KAREN_LIGHT_PROFILES=', 'KAREN_EVALUATE_PROFILES='))]
    if not any(line.startswith('KAREN_INFERENCE_TOKEN=') for line in lines):
        raise ValueError('Existing proxy credential required')
    environment = ('\n'.join(lines) + '\nKAREN_FAST_GREETINGS=1\nKAREN_MODEL_RESIDENCY_LIMIT=2\n'
                   'KAREN_LIGHT_PROFILES=' + ','.join(profiles) + '\nKAREN_EVALUATE_PROFILES=' + str(int(evaluation)) + '\n').encode()
    report = {'applied': False, 'restart': ['karen-inference'] if repair else ['ollama', 'karen-inference'],
              'maintenance': ('task_profile_update' if repair and expected in [TASK_ROUTING_MODULES, EVALUATION_MODULES, VERIFIED_TASK_MODULES, NEURAL_MODULES, LATENCY_MODULES, ADMISSION_MODULES, target]
                              else 'memory_scope_repair' if repair else 'dual_residency'), 'gateway_restart': False,
              'max_resident_models': 2, 'parallel_per_model': 1,
              'inference_admission': 1, 'fast_greetings': True,
              'enabled_profiles': profiles, 'operator_evaluation': evaluation,
              'files': {name: item['sha256'] for name, item in bundle.items()}}
    if not apply:
        return report
    require_idle()
    backup = BACKUP_ROOT / ('inference-upgrade-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    backup.mkdir(mode=0o700, parents=True)
    backup.chmod(0o700)
    for name in bundle:
        atomic(backup / name, FILES[name].read_bytes(), 0o600)
    atomic(backup / 'environment-before', old_environment, 0o600)
    if repair:
        atomic(backup / 'override-before', RESIDENCY_OVERRIDE.read_bytes(), 0o600)
    manifest = {**report['files'], 'environment': hashlib.sha256(environment).hexdigest(),
                'override': hashlib.sha256(override).hexdigest(), 'restart_ollama': not repair}
    atomic(backup / 'manifest.json', json.dumps(manifest).encode(), 0o600)
    changed = False
    try:
        for name, content in decoded.items():
            atomic(FILES[name], content, 0o644)
            changed = True
        atomic(ENVIRONMENT, environment, 0o600)
        RESIDENCY_OVERRIDE.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        atomic(RESIDENCY_OVERRIDE, override, 0o644)
        run('systemctl', 'daemon-reload')
        if not repair:
            run('systemctl', 'restart', 'ollama')
        run('systemctl', 'restart', 'karen-inference')
        if ollama_settings().get('OLLAMA_MAX_LOADED_MODELS') != '2':
            raise RuntimeError('Residency override did not take effect')
        wait_ready()
        report.update(applied=True, backup=str(backup))
        return report
    except Exception:
        if changed:
            rollback_upgrade(backup)
        raise


def rollback_upgrade(backup):
    if os.geteuid() != 0:
        raise ValueError('Root required')
    backup = Path(backup).resolve()
    if backup.parent != BACKUP_ROOT.resolve() or not backup.name.startswith('inference-upgrade-'):
        raise ValueError('Unexpected upgrade backup')
    manifest = json.loads((backup / 'manifest.json').read_text())
    for name in PREVIOUS_MODULES:
        current = hashlib.sha256(FILES[name].read_bytes()).hexdigest()
        old = hashlib.sha256((backup / name).read_bytes()).hexdigest()
        if current not in {old, manifest[name]}:
            raise ValueError('Module has concurrent edits')
    current = hashlib.sha256(ENVIRONMENT.read_bytes()).hexdigest()
    old = hashlib.sha256((backup / 'environment-before').read_bytes()).hexdigest()
    if current not in {old, manifest['environment']}:
        raise ValueError('Environment has concurrent edits')
    if RESIDENCY_OVERRIDE.is_symlink() or (RESIDENCY_OVERRIDE.exists() and
            hashlib.sha256(RESIDENCY_OVERRIDE.read_bytes()).hexdigest() != manifest['override']):
        raise ValueError('Residency override has concurrent edits')
    for name in PREVIOUS_MODULES:
        atomic(FILES[name], (backup / name).read_bytes(), 0o644)
    atomic(ENVIRONMENT, (backup / 'environment-before').read_bytes(), 0o600)
    if (backup / 'override-before').exists():
        atomic(RESIDENCY_OVERRIDE, (backup / 'override-before').read_bytes(), 0o644)
    elif RESIDENCY_OVERRIDE.exists():
        RESIDENCY_OVERRIDE.unlink()  # Exact owned file, never a recursive operation.
    run('systemctl', 'daemon-reload')
    if manifest.get('restart_ollama', True):
        run('systemctl', 'restart', 'ollama')
    run('systemctl', 'restart', 'karen-inference')
    return {'restored': True, 'gateway_restart': False}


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


def install_neural(bundle, bind, apply=False):
    """Reuse atomic writes, idle admission and private backups for the LAN observer.

    Only the inference proxy restarts, after its idle check. The gateway, Ollama,
    configuration, credentials, channels and network settings are never changed.
    """
    import ipaddress
    import socket
    import time
    address = ipaddress.ip_address(bind)
    if os.geteuid() != 0 or address.version != 4 or not address.is_private or address.is_loopback:
        raise ValueError('Root and an existing private LAN address required')
    local = subprocess.check_output(['hostname', '-I'], text=True, timeout=3).split()
    if bind not in local:
        raise ValueError('Address is not assigned to this container')
    files = {name: Path('/opt/karen-tools') / name for name in
             ('server_inference_proxy.py', 'server_neural_events.py', 'server_neural.py',
              'neural_web/index.html', 'neural_web/app.js', 'neural_web/style.css')}
    files['karen-neural.service'] = Path('/etc/systemd/system/karen-neural.service')
    if set(bundle) != set(files):
        raise ValueError('Exact Neural Core bundle required')
    decoded = {}
    for name, item in bundle.items():
        content = base64.b64decode(item['data'], validate=True)
        if len(content) > 2 * 1024 * 1024 or hashlib.sha256(content).hexdigest() != item['sha256']:
            raise ValueError('Neural bundle hash mismatch')
        decoded[name] = content
    for path in files.values():
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError('Refusing symlink deployment')
    proxy = files['server_inference_proxy.py']
    installed = hashlib.sha256(proxy.read_bytes()).hexdigest()
    if installed not in {'6e9b2c4824d647f1740ad7b1b15203f2e883bcf00a2b3f803327ec4435e7dc11',
                         bundle['server_inference_proxy.py']['sha256']}:
        raise ValueError('Installed proxy differs from reviewed source')
    environment = Path('/etc/karen-neural.env')
    # Listen on assigned LAN interfaces after DHCP renewals, without network edits.
    # The HTTP handler still rejects public peers and foreign Host/Origin values.
    content = b'KAREN_NEURAL_BIND=0.0.0.0\nKAREN_NEURAL_PORT=8766\n'
    previous_environment = environment.read_bytes() if environment.exists() else None
    legacy_environment = ('KAREN_NEURAL_BIND=' + bind + '\nKAREN_NEURAL_PORT=8766\n').encode()
    if environment.is_symlink() or previous_environment not in {None, content, legacy_environment}:
        raise ValueError('Existing observer environment requires review')
    report = {'applied': False, 'url': 'http://' + bind + ':8766',
              'gateway_restart': False, 'ollama_restart': False,
              'files': {name: item['sha256'] for name, item in bundle.items()}}
    if not apply:
        return report
    # Static/observer updates cannot interrupt inference and need no idle window.
    proxy_changed = installed != bundle['server_inference_proxy.py']['sha256']
    if proxy_changed:
        require_idle()
    if not environment.exists():
        with socket.socket() as probe:
            probe.bind((bind, 8766))
    backup = BACKUP_ROOT / ('neural-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    backup.mkdir(mode=0o700, parents=True)
    before = {name: path.read_bytes() if path.exists() else None for name, path in files.items()}
    for name, previous in before.items():
        if previous is not None:
            path = backup / name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            atomic(path, previous, 0o600)
    atomic(backup / 'manifest.json', json.dumps(report).encode(), 0o600)
    had_environment = environment.exists()
    if had_environment:
        atomic(backup / 'environment-before', previous_environment, 0o600)
    proxy_restarted = False
    observer_touched = False
    try:
        for name, path in files.items():
            path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
            atomic(path, decoded[name], 0o644)
        atomic(environment, content, 0o600)
        run('systemctl', 'daemon-reload')
        if before['server_inference_proxy.py'] != decoded['server_inference_proxy.py']:
            # Recheck immediately before restart, after staging the files.
            require_idle()
            run('systemctl', 'restart', 'karen-inference')
            proxy_restarted = True
        wait_ready()
        run('systemctl', 'enable', 'karen-neural.service')
        observer_touched = True
        run('systemctl', 'restart', 'karen-neural.service')
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(30):
            try:
                with opener.open(report['url'] + '/health', timeout=2) as response:
                    if json.load(response).get('backend') == 'connected':
                        break
            except OSError:
                pass
            time.sleep(.2)
        else:
            raise RuntimeError('Neural Core did not connect to the real proxy')
        if any(path.read_bytes() != decoded[name] for name, path in files.items()):
            raise RuntimeError('Installed hash verification failed')
        report.update(applied=True, backup=str(backup))
        return report
    except Exception:
        if observer_touched:
            run('systemctl', 'stop', 'karen-neural.service')
        if observer_touched and before['karen-neural.service'] is None:
            run('systemctl', 'disable', 'karen-neural.service')
        for name, previous in before.items():
            if previous is None:
                files[name].unlink(missing_ok=True)
            else:
                atomic(files[name], previous, 0o644)
        if not had_environment:
            environment.unlink(missing_ok=True)
        else:
            atomic(environment, previous_environment, 0o600)
        run('systemctl', 'daemon-reload')
        if proxy_restarted:
            run('systemctl', 'restart', 'karen-inference')
        if observer_touched and before['karen-neural.service'] is not None:
            run('systemctl', 'start', 'karen-neural.service')
        raise


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--activate', action='store_true')
    parser.add_argument('--rollback')
    parser.add_argument('--rollback-upgrade')
    args = parser.parse_args()
    if args.rollback_upgrade:
        print(json.dumps(rollback_upgrade(args.rollback_upgrade)))
    elif args.rollback:
        print(json.dumps(rollback(args.rollback)))
    else:
        print(json.dumps(install(json.load(sys.stdin), args.apply, args.activate)))
