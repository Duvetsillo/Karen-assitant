"""Review or install Neural Core using the existing SSH/pct deployment transport."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--bind', required=True, help='Existing CT101 LAN IPv4 address')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    paths = {name: root / name for name in
             ('server_inference_proxy.py', 'server_neural_events.py', 'server_neural.py',
              'neural_web/index.html', 'neural_web/app.js', 'neural_web/style.css')}
    paths['karen-neural.service'] = root / 'deploy/server/karen-neural.service'
    bundle = {}
    for name, path in paths.items():
        content = path.read_bytes()
        bundle[name] = {'data': base64.b64encode(content).decode(), 'sha256': hashlib.sha256(content).hexdigest()}
    source = (root / 'deploy/server/install_inference.py').read_text(encoding='utf-8')
    code = "scope={'__name__':'neural_installer'}\nexec(" + repr(source) + ",scope)\n"
    code += 'try:\n print(scope["json"].dumps(scope["install_neural"](' + repr(bundle)
    code += ',bind=' + repr(args.bind) + ',apply=' + repr(args.apply) + ')))\n'
    code += 'except scope["MaintenanceBusy"]:\n print("{\\"applied\\":false,\\"deferred\\":true}")\n raise SystemExit(2)\n'
    result = subprocess.run(['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
                             'karen-local', 'pct', 'exec', '101', '--', 'python3', '-B', '-'],
                            input=code, capture_output=True, text=True, encoding='utf-8', timeout=90)
    if result.returncode not in {0, 2}:
        # Tracebacks may include private infrastructure paths; retain locally only.
        print(json.dumps({'ok': False, 'error': 'neural_deployment_not_completed'}))
        return 1
    print(json.dumps(json.loads(result.stdout)))
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
