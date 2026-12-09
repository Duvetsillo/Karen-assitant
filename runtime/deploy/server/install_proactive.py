"""Focused deployment; preserve summaries, credentials, models, permissions and processes."""
import base64
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path('/opt/karen-tools')
DB = Path('/var/lib/karen/.openclaw/state/openclaw.sqlite')
BACKUPS = Path('/var/lib/karen/backups')
EXPECTED = {'server_daily.py': '1cb7769002feace62f5f8f64d12a03c0abd2ca745c231e62329d3e4cbaf7fb3a',
            'server_assistant.py': '2dcb86a5af7781695f68354da73b56bf6c5d5614a2d0092b8f933a6ddaccff1a'}
NAME = 'karen-important-mail-alerts'


def cli(*args):
    result = subprocess.run(['runuser', '-u', 'karen', '--', 'env', 'HOME=/var/lib/karen',
        'PATH=/opt/karen-node/bin:/usr/bin:/bin', '/opt/karen-openclaw/node_modules/.bin/openclaw',
        'cron', *args], capture_output=True, text=True, timeout=45)
    if result.returncode:
        raise RuntimeError('Cron operation failed: ' + args[0])
    return json.loads(result.stdout) if result.stdout.strip() else {}


def jobs():
    with closing(sqlite3.connect('file:' + str(DB) + '?mode=ro', uri=True)) as db:
        return [json.loads(row[0]) for row in db.execute('SELECT job_json FROM cron_jobs')]


def install(bundle, apply=False):
    if os.geteuid() != 0 or set(bundle) != {*EXPECTED, 'server_mail_alerts.py', 'contextual_intelligence.py'}:
        raise ValueError('Root and exact reviewed package required')
    data = {}
    for name, entry in bundle.items():
        raw = base64.b64decode(entry['data'], validate=True)
        if hashlib.sha256(raw).hexdigest() != entry['sha256']:
            raise ValueError('Package hash mismatch')
        compile(raw, name, 'exec')
        data[name] = raw
    before = jobs()
    morning = [job for job in before if job.get('name') == 'karen-morning-briefing']
    alerts = [job for job in before if job.get('name') == NAME]
    if len(morning) != 1 or len(alerts) > 1:
        raise ValueError('Ambiguous existing jobs')
    delivery = morning[0]['delivery']
    if delivery.get('mode') != 'announce' or delivery.get('channel') != 'whatsapp' or not delivery.get('to'):
        raise ValueError('Existing authorized destination unavailable')
    if alerts:
        if all((ROOT / name).exists() and hashlib.sha256((ROOT / name).read_bytes()).hexdigest() ==
               bundle[name]['sha256'] for name in bundle) and alerts[0].get('enabled'):
            return {'applied': False, 'already_installed': True, 'job_id': alerts[0]['id']}
        raise ValueError('Existing alert installation needs a separately reviewed update')
    for name, expected in EXPECTED.items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError('Deployed source differs; preserve changes first: ' + name)
    if (ROOT / 'server_mail_alerts.py').exists() or (ROOT / 'contextual_intelligence.py').exists():
        raise ValueError('Unexpected existing mail module')
    report = {'applied': False, 'preserved_jobs': len(before), 'interval_minutes': 5,
              'quiet_hours': '23:30–07:00 America/Santo_Domingo', 'same_whatsapp_destination': True}
    if not apply:
        return report
    with closing(sqlite3.connect(DB)) as db:
        if db.execute("SELECT 1 FROM cron_run_receipts WHERE status='running' LIMIT 1").fetchone():
            raise ValueError('Wait for active scheduled work before deployment')
    backup = BACKUPS / ('proactive-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    backup.mkdir(parents=True, mode=0o700)
    (backup / 'cron-before.json').write_text(json.dumps(before), encoding='utf-8')
    os.chmod(backup / 'cron-before.json', 0o600)
    with closing(sqlite3.connect(DB)) as source, closing(sqlite3.connect(backup / 'state.sqlite')) as target:
        source.backup(target)
    for name in EXPECTED:
        (backup / name).write_bytes((ROOT / name).read_bytes())
    identity = None
    try:
        for name, raw in data.items():
            candidate = ROOT / (name + '.proactive-tmp')
            candidate.write_bytes(raw)
            os.chmod(candidate, 0o644)
            candidate.replace(ROOT / name)
        initial = ['/opt/karen-tools/venv/bin/python', '/opt/karen-tools/server_mail_alerts.py',
                   'scheduled', '--job-id', 'pending']
        result = cli('add', '--name', NAME, '--disabled', '--cron', '*/5 7-23 * * *',
                     '--tz', 'America/Santo_Domingo', '--session', 'isolated',
                     '--command-argv', json.dumps(initial), '--no-deliver',
                     '--declaration-key', 'karen-important-mail-alerts-v1')
        identity = result.get('id') or result.get('job', {}).get('id')
        if not identity:
            raise ValueError('Alert job id missing')
        argv = [*initial[:-1], identity]
        options = ['edit', identity, '--exact', '--command-argv', json.dumps(argv),
                   '--timeout-seconds', '300', '--no-output-timeout-seconds', '300',
                   '--output-max-bytes', '65536', '--announce', '--channel', 'whatsapp', '--to', delivery['to']]
        if delivery.get('accountId'):
            options += ['--account', delivery['accountId']]
        cli(*options)
        sys.path.insert(0, str(ROOT))
        from server_mail_alerts import MailAlertContext
        MailAlertContext(DB).activate()
        cli('enable', identity)
        after = jobs()
        current = next(job for job in after if job['id'] == identity)
        if (not current.get('enabled') or current['payload']['argv'] != argv or
                current['delivery'].get('to') != delivery['to'] or
                current['schedule'].get('tz') != 'America/Santo_Domingo'):
            raise ValueError('Installed job did not match reviewed specification')
        if any(next(job for job in after if job['id'] == old['id']) != old for old in before):
            raise ValueError('Existing cron specification changed')
        report.update(applied=True, backup=str(backup), job_id=identity)
        (backup / 'installation.json').write_text(json.dumps(report), encoding='utf-8')
        return report
    except Exception:
        if identity:
            cli('disable', identity)
        for name in EXPECTED:
            (ROOT / name).write_bytes((backup / name).read_bytes())
        (ROOT / 'server_mail_alerts.py').unlink(missing_ok=True)
        (ROOT / 'contextual_intelligence.py').unlink(missing_ok=True)
        raise
