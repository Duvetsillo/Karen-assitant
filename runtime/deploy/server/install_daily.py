"""Run as root INSIDE the existing server CT, with a reviewed JSON bundle on stdin.

The bundle maps server_daily.py, server_assistant.py and karen-briefing to base64
content and SHA256. Uses the installed gateway CLI; never edits cron tables.
Backups are private. No message is generated or sent by this installer.
"""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

FILES = {'contextual_intelligence.py': Path('/opt/karen-tools/contextual_intelligence.py'),
         'server_daily.py': Path('/opt/karen-tools/server_daily.py'),
         'server_assistant.py': Path('/opt/karen-tools/server_assistant.py'),
         'karen-briefing': Path('/opt/karen-tools/bin/karen-briefing')}
DATABASE = Path('/var/lib/karen/.openclaw/state/openclaw.sqlite')
TZ = 'America/Santo_Domingo'


def cli(*args):
    result = subprocess.run(['runuser', '-u', 'karen', '--', 'env',
        'HOME=/var/lib/karen', 'PATH=/opt/karen-node/bin:/usr/local/bin:/usr/bin:/bin',
        '/opt/karen-openclaw/node_modules/.bin/openclaw', 'cron', *args],
        capture_output=True, text=True, timeout=45)
    if result.returncode:
        # The CLI can echo private recipients/configuration on errors.
        raise RuntimeError('La operación cron no se completó: ' + args[0])
    return json.loads(result.stdout) if result.stdout.strip() else {}


def jobs():
    db = sqlite3.connect('file:' + str(DATABASE) + '?mode=ro', uri=True)
    try:
        return [json.loads(row[0]) for row in db.execute('SELECT job_json FROM cron_jobs')]
    finally:
        db.close()


def install(bundle, apply=False):
    if os.geteuid() != 0 or set(bundle) != set(FILES):
        raise ValueError('Se requiere root en el CT y un paquete exacto.')
    decoded = {}
    for name, entry in bundle.items():
        data = base64.b64decode(entry['data'], validate=True)
        if hashlib.sha256(data).hexdigest() != entry['sha256']:
            raise ValueError('Hash del paquete no válido.')
        if name.endswith('.py'):
            compile(data, name, 'exec')
        elif subprocess.run(['sh', '-n'], input=data, capture_output=True).returncode:
            raise ValueError('Wrapper no válido.')
        decoded[name] = data
    before = jobs()
    mornings = [j for j in before if j.get('name') == 'karen-morning-briefing']
    if len(mornings) != 1:
        raise ValueError('Se requiere exactamente la tarea matutina original.')
    morning = mornings[0]
    expr = morning['schedule']['expr'].split()
    if len(expr) != 5 or not expr[0].isdigit() or not expr[1].isdigit() or expr[2:] != ['*', '*', '*']:
        raise ValueError('Horario matutino requiere revisión manual.')
    morning_time = f'{int(expr[1]):02d}:{int(expr[0]):02d}'
    delivery = morning['delivery']
    if delivery.get('mode') != 'announce' or delivery.get('channel') != 'whatsapp' or not delivery.get('to'):
        raise ValueError('Destino matutino existente no verificable.')
    report = {'applied': False, 'morning_preserved': morning_time, 'timezone': TZ,
              'files': {name: bundle[name]['sha256'] for name in FILES}, 'slots': 4}
    if not apply:
        return report
    db = sqlite3.connect(DATABASE)
    try:
        if db.execute("SELECT 1 FROM cron_run_receipts WHERE status='running' AND job_id=?", (morning['id'],)).fetchone():
            raise ValueError('El resumen matutino está ejecutándose; no modificar.')
    finally:
        db.close()
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup = Path('/var/lib/karen/backups') / ('daily-' + stamp)
    backup.mkdir(parents=True, mode=0o700)
    backup.chmod(0o700)
    (backup / 'cron-before.json').write_text(json.dumps(before), encoding='utf-8')
    os.chmod(backup / 'cron-before.json', 0o600)
    db = sqlite3.connect(DATABASE)
    dest = sqlite3.connect(backup / 'gateway-before.sqlite')
    try:
        db.backup(dest)
    finally:
        db.close()
        dest.close()
    os.chmod(backup / 'gateway-before.sqlite', 0o600)
    for name, path in FILES.items():
        if path.exists():
            (backup / name).write_bytes(path.read_bytes())
            os.chmod(backup / name, 0o600)
    created = []
    cli('disable', morning['id'])
    try:
        for name, path in FILES.items():
            staging = path.with_suffix(path.suffix + '.daily-new')
            staging.write_bytes(decoded[name])
            os.chown(staging, 0, 0)
            os.chmod(staging, 0o755 if name == 'karen-briefing' else 0o644)
            os.replace(staging, path)
        prefix = ['/opt/karen-tools/bin/karen-briefing', 'scheduled']
        definitions = [('morning', morning['schedule']['expr']), ('midday', '0 13 * * *'),
                       ('afternoon', '0 15 * * *'), ('night', '30 23 * * *')]
        ids = {}
        for slot, cron in definitions:
            name = 'karen-' + slot + '-briefing'
            matches = [j for j in before if j.get('name') == name]
            if len(matches) > 1:
                raise ValueError('Nombre de rutina duplicado.')
            if matches:
                identity = matches[0]['id']
                cli('disable', identity)
            else:
                result = cli('add', '--name', name, '--disabled', '--cron', cron, '--tz', TZ,
                             '--session', 'isolated', '--command-argv', json.dumps(prefix + ['--slot', slot]),
                             '--no-deliver', '--declaration-key', 'karen-daily-' + slot + '-v1')
                identity = result.get('id') or result.get('job', {}).get('id')
                if not identity:
                    raise ValueError('Identificador de tarea no recibido.')
                created.append(identity)
            argv = prefix + ['--slot', slot, '--job-id', identity, '--morning', morning_time]
            options = ['edit', identity, '--cron', cron, '--tz', TZ, '--exact',
                       '--command-argv', json.dumps(argv), '--timeout-seconds', '300',
                       '--no-output-timeout-seconds', '300', '--output-max-bytes', '65536',
                       '--announce', '--channel', delivery['channel'], '--to', delivery['to']]
            if delivery.get('accountId'):
                options += ['--account', delivery['accountId']]
            cli(*options)
            ids[slot] = identity
        # Only the dedicated daily namespace is added. No memory or cron rows are rewritten.
        sys.path.insert(0, '/opt/karen-tools')
        from server_daily import DailyContext
        DailyContext(DATABASE)
        for identity in ids.values():
            cli('enable', identity)
        final = jobs()
        result = [j for j in final if j['id'] in ids.values()]
        if len(result) != 4 or any(not j['enabled'] or j['delivery'].get('to') != delivery['to'] or
            j['schedule'].get('tz') != TZ or j['payload']['kind'] != 'command' for j in result):
            raise ValueError('Verificación final del scheduler falló.')
        report.update(applied=True, backup=str(backup), jobs=[{
            'id': j['id'], 'name': j['name'], 'enabled': j['enabled'],
            'schedule': j['schedule'], 'same_recipient': j['delivery']['to'] == delivery['to']}
            for j in result])
        (backup / 'installation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        return report
    except Exception:
        # First suppress new work. Preserve backup and existing daily history.
        for job in jobs():
            if job['id'] in created or job.get('name', '').startswith('karen-') and job.get('name', '').endswith('-briefing'):
                cli('disable', job['id'])
        for name, path in FILES.items():
            original = backup / name
            if original.exists():
                path.write_bytes(original.read_bytes())
                os.chmod(path, 0o755 if name == 'karen-briefing' else 0o644)
        # The original morning specification is restored through the gateway API.
        old = morning['payload']
        cli('edit', morning['id'], '--cron', morning['schedule']['expr'],
            '--tz', morning['schedule'].get('tz', TZ), '--command-argv', json.dumps(old['argv']),
            '--timeout-seconds', str(old.get('timeoutSeconds', 900)),
            '--no-output-timeout-seconds', str(old.get('noOutputTimeoutSeconds', 900)),
            '--output-max-bytes', str(old.get('outputMaxBytes', 12000)))
        if morning.get('enabled'):
            cli('enable', morning['id'])
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        print(json.dumps(install(json.load(sys.stdin), args.apply), ensure_ascii=False))
    except Exception:
        print('Instalación diaria no completada; revisar respaldo privado.', file=sys.stderr)
        raise SystemExit(1)
