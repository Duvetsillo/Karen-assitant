"""Review (default) or install the server-only daily package over existing SSH.

No credentials or recipients pass through this client. The server installer
reuses the authorized morning destination and creates protected local backups.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    paths = {'contextual_intelligence.py': root / 'contextual_intelligence.py',
             'server_daily.py': root / 'server_daily.py',
             'server_assistant.py': root / 'server_assistant.py',
             'karen-briefing': root / 'deploy/server/karen-briefing'}
    bundle = {}
    for name, path in paths.items():
        content = path.read_bytes()
        bundle[name] = {'data': base64.b64encode(content).decode(),
                        'sha256': hashlib.sha256(content).hexdigest()}
    source = (root / 'deploy/server/install_daily.py').read_text(encoding='utf-8')
    code = "scope={'__name__':'daily_installer'}\nexec(" + repr(source) + ",scope)\n"
    code += 'print(scope["json"].dumps(scope["install"](' + repr(bundle) + ',apply=' + repr(args.apply) + ')))\n'
    result = subprocess.run(['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                             'karen-local', 'pct', 'exec', '101', '--', 'python3', '-B', '-'],
                            input=code, capture_output=True, text=True, encoding='utf-8', timeout=300)
    if result.returncode:
        print('Despliegue no completado; revisar diagnóstico privado del servidor.')
        return result.returncode
    report = json.loads(result.stdout)
    directory = root / '.private/daily-release-20261203'
    directory.mkdir(parents=True, exist_ok=True)
    (directory / ('apply.json' if args.apply else 'plan.json')).write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
