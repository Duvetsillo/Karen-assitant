"""Read-only Karen health snapshot. Does not expose payloads or send messages."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import time

STATE = '/var/lib/karen/.openclaw/state/openclaw.sqlite'
AUDIT = '/var/lib/mindspace-guardian/audit.sqlite'
UNITS = ('karen-assistant', 'karen-inference', 'mindspace-core',
         'mindspace-guardian', 'karen-resident-relay')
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


def cron_status(path):
    try:
        with open_readonly(path) as db:
            rows = db.execute(
                "SELECT name, enabled, state_json FROM cron_jobs WHERE name IN (?,?,?,?,?)",
                JOBS).fetchall()
        jobs = {}
        for name, enabled, raw in rows:
            status = json.loads(raw or '{}')
            if isinstance(status, dict):
                jobs[name] = {
                    'enabled': bool(enabled),
                    'last_run': safe_value(status.get('lastRunStatus'), RUN_STATES),
                    'last_delivery': safe_value(status.get('lastDeliveryStatus'), DELIVERY_STATES),
                    'last_run_at_ms': numeric(status.get('lastRunAtMs')),
                    'consecutive_errors': numeric(status.get('consecutiveErrors')),
                }
        return {'available': True, 'jobs': jobs}
    except (OSError, sqlite3.Error, ValueError, TypeError):
        return {'available': False}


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
    result = {}
    for unit in UNITS:
        try:
            run = subprocess.run(['systemctl', 'is-active', unit], capture_output=True,
                                 text=True, timeout=2, check=False)
            result[unit] = safe_value(run.stdout.strip(), ('active', 'inactive', 'failed',
                                                           'activating', 'deactivating'))
        except (OSError, subprocess.TimeoutExpired):
            result[unit] = None
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', default=STATE)
    parser.add_argument('--audit', default=AUDIT)
    parser.add_argument('--minutes', type=int, default=60)
    args = parser.parse_args()
    if not 1 <= args.minutes <= 1440:
        parser.error('--minutes must be between 1 and 1440')
    print(json.dumps({'services': services(), 'cron': cron_status(args.state),
                      'residents': resident_status(args.audit, time.time() - args.minutes * 60)},
                     indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
