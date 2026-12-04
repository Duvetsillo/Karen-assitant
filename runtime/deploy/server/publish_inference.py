"""Review by default. --apply installs; --activate routes the existing gateway.

Explicit operator deployment only. No channels, messages or host changes.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--activate', action='store_true')
    parser.add_argument('--upgrade', action='store_true', help='Reviewed dual-residency upgrade; restarts Ollama only with --apply')
    parser.add_argument('--profiles', help='Comma-separated verified text profiles for an upgrade')
    parser.add_argument('--evaluate-profiles', action='store_true', help='Temporary authenticated operator evaluation; does not promote profiles')
    args = parser.parse_args()
    if args.activate and not args.apply:
        parser.error('--activate requires --apply')
    root = Path(__file__).resolve().parents[2]
    bundle = {}
    for name, path in {
        'server_inference.py': root / 'server_inference.py',
        'server_inference_proxy.py': root / 'server_inference_proxy.py',
        'server_neural_events.py': root / 'server_neural_events.py',
        'karen-inference.service': root / 'deploy/server/karen-inference.service',
    }.items():
        content = path.read_bytes()
        if args.upgrade and name in {'karen-inference.service', 'server_neural_events.py'}:
            continue
        bundle[name] = {'data': base64.b64encode(content).decode(),
                        'sha256': hashlib.sha256(content).hexdigest()}
    source = (root / 'deploy/server/install_inference.py').read_text(encoding='utf-8')
    code = "scope={'__name__':'inference_installer'}\nexec(" + repr(source) + ",scope)\n"
    if args.upgrade:
        # Dependency changes travel through the reviewed Neural Core installer.
        # Never restart a proxy whose event module is absent or differs locally.
        event_hash = hashlib.sha256((root / 'server_neural_events.py').read_bytes()).hexdigest()
        code += 'assert scope["hashlib"].sha256(scope["Path"]("/opt/karen-tools/server_neural_events.py").read_bytes()).hexdigest() == ' + repr(event_hash) + ', "Deploy Neural Core dependency before inference upgrade"\n'
        profiles = args.profiles.split(',') if args.profiles else None
        code += 'try:\n print(scope["json"].dumps(scope["upgrade"](' + repr(bundle) + ',apply=' + repr(args.apply)
        code += ',profiles=' + repr(profiles) + ',evaluation=' + repr(args.evaluate_profiles) + ')))\n'
        code += 'except scope["MaintenanceBusy"]:\n print(scope["json"].dumps({"applied":False,"deferred":True,"reason":"inference_active"}))\n raise SystemExit(2)\n'
    else:
        code += 'print(scope["json"].dumps(scope["install"](' + repr(bundle) + ',apply=' + repr(args.apply)
        code += ',activate=' + repr(args.activate) + ')))\n'
    result = subprocess.run(['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
                             'karen-local', 'pct', 'exec', '101', '--', 'python3', '-B', '-'],
                            input=code, capture_output=True, text=True, encoding='utf-8', timeout=90)
    if result.returncode not in {0, 2}:
        print(json.dumps({'ok': False, 'error': 'deployment_not_completed'}))
        return 1
    print(json.dumps(json.loads(result.stdout)))
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
