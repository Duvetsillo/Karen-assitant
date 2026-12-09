"""Preview/install grounded suggestions and mail alerts in CT101 through existing SSH."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--contextual', action='store_true', help='Review the exact contextual upgrade.')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    bundle = {}
    for name in ('server_daily.py', 'server_assistant.py', 'server_mail_alerts.py', 'contextual_intelligence.py'):
        data = (root / name).read_bytes()
        compile(data, name, 'exec')
        bundle[name] = {'data': base64.b64encode(data).decode(), 'sha256': hashlib.sha256(data).hexdigest()}
    source = Path(__file__).with_name('install_proactive.py').read_text(encoding='utf-8')
    code = "scope={'__name__':'proactive_installer'}\nexec(" + repr(source) + ',scope)\n'
    if args.contextual:
        raw = (root / '.private/contextual_intelligence.json').read_bytes()
        profile_entry = {'data': base64.b64encode(raw).decode(), 'sha256': hashlib.sha256(raw).hexdigest()}
        code += 'print(scope["json"].dumps(scope["update_contextual"](' + repr(bundle) + ',' + repr(profile_entry) + ',apply=' + repr(args.apply) + ')))\n'
    else:
        code += 'print(scope["json"].dumps(scope["install"](' + repr(bundle) + ',apply=' + repr(args.apply) + ')))\n'
    result = subprocess.run(['ssh', '-T', '-o', 'BatchMode=yes', 'karen-local',
                             'pct', 'exec', '101', '--', 'python3', '-B', '-'],
                            input=code, text=True, encoding='utf-8', capture_output=True, timeout=180)
    if result.returncode:
        print('Instalación no completada; revisar diagnóstico privado en CT101.')
        return result.returncode
    print(result.stdout.strip())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
