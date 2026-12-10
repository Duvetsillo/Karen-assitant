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
CONTEXTUAL_BASELINE = {
    'server_daily.py': 'b3ebd420b1ced40e0a53e0bb1d4aaf74c243dcbfec60c7255a3ae310669ae82e',
    'server_assistant.py': '17d626280b8c58cdf9662d68c5382a0c24d3df8b77f13159877101647f2ae69a',
    'server_mail_alerts.py': '3e33adfd820d3b70ec911a727740c0c7faca2192e5619ff8aed845c2c38b565b'}
CONTEXTUAL_V1 = {'contextual_intelligence.py': '42b0b75d8aeb7987129c6e00916814ce3afc28755b440150aae0c0022c8639e6', 'server_daily.py': 'd137b7cddc8879c5c22922059ca1bfb833bab25b9e106daf8b73cbeea11af699', 'server_assistant.py': 'be90a6071359fcbe8538c56826b221f86daaeea80dcc041950b4965628a12c9c', 'server_mail_alerts.py': 'ef4ae62841778e6ba066e4138a80f84d4f3844b22c99d83f5509b95abca66bbe'}
PROFILE = Path('/var/lib/karen/contextual_intelligence.json')


def service_gid():
    import pwd
    return pwd.getpwnam('karen').pw_gid


def atomic_write(path, raw, mode, uid=0, gid=0):
    staging = path.with_name(path.name + '.contextual-new')
    created = False
    try:
        with staging.open('xb') as output:
            created = True
            os.chmod(staging, mode)
            output.write(raw)
        os.chown(staging, uid, gid)
        os.replace(staging, path)
    finally:
        if created:
            staging.unlink(missing_ok=True)


def update_contextual(bundle, profile_entry, apply=False):
    """Exact reviewed upgrade; no scheduler edits, restarts or production test runs."""
    names = {'contextual_intelligence.py', *CONTEXTUAL_BASELINE}
    if os.geteuid() != 0 or set(bundle) != names:
        raise ValueError('Root and exact contextual package required')
    decoded = {}
    for name, entry in bundle.items():
        raw = base64.b64decode(entry['data'], validate=True)
        if hashlib.sha256(raw).hexdigest() != entry['sha256']:
            raise ValueError('Package hash mismatch')
        compile(raw, name, 'exec')
        decoded[name] = raw
    raw_profile = base64.b64decode(profile_entry['data'], validate=True)
    if len(raw_profile) > 65536 or hashlib.sha256(raw_profile).hexdigest() != profile_entry['sha256']:
        raise ValueError('Invalid private profile')
    profile = json.loads(raw_profile)
    if profile.get('timezone') != 'America/Santo_Domingo' or not isinstance(profile.get('places'), list):
        raise ValueError('Invalid private geography')
    for place in profile['places']:
        if not isinstance(place.get('name'), str) or not isinstance(place.get('services'), list):
            raise ValueError('Invalid place')
        if type(place.get('visit_minutes', 15)) is not int or not 1 <= place.get('visit_minutes', 15) <= 120:
            raise ValueError('Invalid visit duration')
    before = jobs()
    expected_jobs = {'karen-' + slot + '-briefing' for slot in ('morning', 'midday', 'afternoon', 'night')} | {NAME}
    if any(sum(j.get('name') == name for j in before) != 1 for name in expected_jobs):
        raise ValueError('Expected existing routines unavailable')
    targets = {name: ROOT / name for name in names}
    originals = {name: path.read_bytes() if path.exists() else None for name, path in targets.items()}
    if all(originals[n] == decoded[n] for n in names) and PROFILE.exists() and PROFILE.read_bytes() == raw_profile:
        return {'applied': False, 'already_installed': True, 'preserved_jobs': len(before)}
    upgrading = originals['contextual_intelligence.py'] is not None
    if PROFILE.exists() and PROFILE.read_bytes() != raw_profile:
        raise ValueError('Preserve corrected private profile before updating')
    baseline = CONTEXTUAL_V1 if upgrading else CONTEXTUAL_BASELINE
    for name, expected in baseline.items():
        if originals[name] is None or hashlib.sha256(originals[name].replace(b'\r\n', b'\n')).hexdigest() != expected:
            raise ValueError('Source differs from reviewed baseline: ' + name)
    report = {'applied': False, 'baseline': '6d31008' if upgrading else 'db401de', 'source_files': len(names),
              'private_profile': True, 'preserved_jobs': len(before), 'restarts': 0}
    if not apply:
        return report
    with closing(sqlite3.connect('file:' + str(DB) + '?mode=ro', uri=True)) as db:
        if db.execute("SELECT 1 FROM cron_run_receipts WHERE status='running' LIMIT 1").fetchone():
            raise ValueError('Wait for active scheduled work before deployment')
    backup = BACKUPS / ('contextual-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    backup.mkdir(parents=True, mode=0o700)
    metadata = {}
    for name, raw in originals.items():
        if raw is not None:
            info = targets[name].stat()
            metadata[name] = (info.st_mode & 0o777, info.st_uid, info.st_gid)
            (backup / name).write_bytes(raw)
            os.chmod(backup / name, 0o600)
    changed = []
    try:
        # Install the dependency first; old and new readers retain compatible APIs.
        for name in ['contextual_intelligence.py', 'server_assistant.py', 'server_daily.py', 'server_mail_alerts.py']:
            atomic_write(targets[name], decoded[name], 0o644)
            changed.append(name)
        if not PROFILE.exists():
            atomic_write(PROFILE, raw_profile, 0o440, gid=service_gid())
            changed.append('profile')
        if any(targets[n].read_bytes() != decoded[n] for n in names) or PROFILE.read_bytes() != raw_profile:
            raise ValueError('Installed file verification failed')
        if jobs() != before:
            raise ValueError('Cron changed during update; inspect concurrent changes')
    except Exception:
        for name in reversed(changed):
            if name == 'profile':
                PROFILE.unlink(missing_ok=True)
            elif originals[name] is None:
                targets[name].unlink(missing_ok=True)
            else:
                atomic_write(targets[name], originals[name], *metadata[name])
        raise
    report.update(applied=True, backup=str(backup))
    (backup / 'installation.json').write_text(json.dumps(report), encoding='utf-8')
    return report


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
