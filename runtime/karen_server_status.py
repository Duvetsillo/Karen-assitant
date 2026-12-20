"""Read-only Karen health snapshot. Does not expose payloads or send messages."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

STATE = '/var/lib/karen/.openclaw/state/openclaw.sqlite'
AUDIT = '/var/lib/mindspace-guardian/audit.sqlite'
UNITS = ('karen-assistant', 'karen-inference', 'mindspace-core',
         'mindspace-guardian', 'karen-resident-relay', 'ollama', 'karen-syncthing',
         'karen-browser-read', 'karen-note-guardian', 'karen-calendar-guardian')
JOBS = ('karen-important-mail-alerts', 'karen-morning-briefing',
        'karen-midday-briefing', 'karen-afternoon-briefing', 'karen-night-briefing')
RUN_STATES = ('ok', 'error', 'skipped')
DELIVERY_STATES = ('delivered', 'not-delivered', 'not-requested', 'unknown')


def safe_value(value, allowed):
    return value if isinstance(value, str) and value in allowed else None


def numeric(value):
    return value if type(value) in (int, float) else None


def open_readonly(path):
    return closing(sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro',
                                   uri=True, timeout=2))


def json_object(raw):
    try:
        value = json.loads(raw or '{}')
    except (ValueError, TypeError):
        return {}
    return value if isinstance(value, dict) else {}


def cron_schedule(raw):
    schedule = json_object(raw).get('schedule')
    if not isinstance(schedule, dict) or schedule.get('kind') != 'cron':
        return None
    expression = schedule.get('expr')
    if not isinstance(expression, str) or len(expression) > 80:
        return None
    if not re.fullmatch(r'[0-9*/,-]+(?: [0-9*/,-]+){4,5}', expression):
        return None
    timezone = schedule.get('tz')
    if not isinstance(timezone, str) or len(timezone) > 80:
        return None
    try:
        ZoneInfo(timezone)
    except (OSError, ValueError, ZoneInfoNotFoundError):
        return None
    return {'expression': expression, 'timezone': timezone}


def cron_status(path):
    try:
        with open_readonly(path) as db:
            columns = {row[1] for row in db.execute('PRAGMA table_info(cron_jobs)')}
            schedule_column = 'job_json' if 'job_json' in columns else 'NULL'
            rows = db.execute(
                f"SELECT name, enabled, state_json, {schedule_column} FROM cron_jobs "
                "WHERE name IN (?,?,?,?,?)", JOBS).fetchall()
    except (OSError, sqlite3.Error):
        return {'available': False}
    jobs = {}
    for name, enabled, raw, declaration in rows:
        status = json_object(raw)
        jobs[name] = {
            'enabled': bool(enabled),
            'schedule': cron_schedule(declaration),
            'last_run': safe_value(status.get('lastRunStatus'), RUN_STATES),
            'last_delivery': safe_value(status.get('lastDeliveryStatus'), DELIVERY_STATES),
            'last_run_at_ms': numeric(status.get('lastRunAtMs')),
            'consecutive_errors': numeric(status.get('consecutiveErrors')),
        }
    return {'available': True, 'jobs': jobs}


def storage_status(path):
    try:
        usage = shutil.disk_usage(Path(path).parent)
    except OSError:
        return {'available': False}
    return {'available': True, 'total_bytes': usage.total, 'free_bytes': usage.free}


def resident_status(path, since):
    try:
        with open_readonly(path) as db:
            rows = db.execute(
                "SELECT agent, decision, COUNT(*) FROM audit "
                "WHERE agent IN ('aqua','rebecca') AND action='chat.text' AND at>=? "
                "AND decision IN ('permitted','complete','denied') GROUP BY agent,decision",
                (since,)).fetchall()
        result = {agent: {} for agent in ('aqua', 'rebecca')}
        for agent, decision, count in rows:
            result[agent][decision] = count
        return {'available': True, 'guardian_jobs_since': result,
                'note': 'Includes local requests; not proof of WhatsApp delivery.'}
    except (OSError, sqlite3.Error):
        return {'available': False}


def services():
    try:
        run = subprocess.run(['systemctl', 'is-active', *UNITS], capture_output=True,
                             text=True, timeout=2, check=False)
        statuses = run.stdout.splitlines()
        if len(statuses) == len(UNITS):
            allowed = ('active', 'inactive', 'failed', 'activating', 'deactivating')
            return {unit: safe_value(status, allowed) for unit, status in zip(UNITS, statuses)}
    except (OSError, subprocess.TimeoutExpired):
        pass
    return dict.fromkeys(UNITS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', default=STATE)
    parser.add_argument('--audit', default=AUDIT)
    parser.add_argument('--minutes', type=int, default=60)
    args = parser.parse_args()
    if not 1 <= args.minutes <= 1440:
        parser.error('--minutes must be between 1 and 1440')
    print(json.dumps({'services': services(), 'cron': cron_status(args.state),
                      'storage': storage_status(args.state),
                      'residents': resident_status(args.audit, time.time() - args.minutes * 60)},
                     indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
