"""Read-only Gmail polling; OpenClaw alone delivers stdout to the existing owner."""
import argparse
from datetime import datetime
import json
import os
import time

from server_daily import DailyContext, DEFAULT_DB, TZ, importance, normalize

QUERY = ('is:unread newer_than:1d -in:spam -in:trash -category:promotions -category:social '
         '{is:important is:starred subject:urgente subject:vencimiento subject:entrevista '
         'subject:"security alert" subject:"alerta de seguridad"}')


class MailAlertContext(DailyContext):
    def __init__(self, path):
        super().__init__(path)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS karen_mail_alert_policy '
                       '(singleton INTEGER PRIMARY KEY CHECK(singleton=1), activated REAL NOT NULL)')
            if 'page_token' not in {row[1] for row in db.execute('PRAGMA table_info(karen_mail_alert_policy)')}:
                db.execute('ALTER TABLE karen_mail_alert_policy ADD COLUMN page_token TEXT')

    def activate(self, stamp=None):
        # Explicit administrative installation sets the baseline once, not every poll/restart.
        with self.connect() as db:
            db.execute('INSERT OR IGNORE INTO karen_mail_alert_policy (singleton,activated) VALUES (1,?)',
                       (time.time() if stamp is None else stamp,))

    def cursor(self, token=None, *, write=False):
        with self.connect() as db:
            if write:
                db.execute('UPDATE karen_mail_alert_policy SET page_token=? WHERE singleton=1', (token,))
            else:
                return db.execute('SELECT page_token FROM karen_mail_alert_policy WHERE singleton=1').fetchone()[0]

    def activation(self):
        with self.connect() as db:
            row = db.execute('SELECT activated FROM karen_mail_alert_policy WHERE singleton=1').fetchone()
        if not row:
            raise ValueError('Mail alerts require explicit activation')
        return row[0]

    def seen(self, since):
        with self.connect() as db:
            rows = db.execute("SELECT slot,state,result_json FROM karen_daily_runs WHERE started>=? "
                              "AND result_json IS NOT NULL AND state IN ('prepared','delivered')", (since,)).fetchall()
        return {item for row in rows if row['state'] == 'delivered' or row['slot'].startswith('mail-alert:')
                for item in json.loads(row['result_json']).get('communicated_mail', [])}

    def empty(self, run_id):
        with self.connect() as db:
            db.execute("UPDATE karen_daily_runs SET state='empty' WHERE run_id=? AND state='running'", (run_id,))


def select_messages(messages, activated, seen):
    selected = []
    for item in messages:
        labels = set(item.get('labels', []))
        try:
            received = int(item.get('received_at_ms', '')) / 1000
        except (TypeError, ValueError):
            continue
        if received < activated or item.get('id') in seen or 'UNREAD' not in labels:
            continue
        if item.get('bulk') and 'STARRED' not in labels:
            continue
        if labels & {'IMPORTANT', 'STARRED'} or importance(item.get('subject', '')) >= 80 or any(
                term in item.get('subject', '').casefold() for term in ('urgente', 'security alert', 'alerta de seguridad')):
            selected.append(item)
    return selected


def scheduled(secrets, store, job_id, now=None, reader=None):
    from server_assistant import GmailReader
    now = (now or datetime.now(TZ)).astimezone(TZ)
    # Quiet hours keep the nightly briefing focused on tomorrow.
    if now.hour < 7 or (now.hour, now.minute) >= (23, 30):
        return None
    activated = store.activation()
    store.reconcile()
    stamp = now.timestamp()
    slot = 'mail-alert:' + str(int(stamp) // 300)
    run_id = store.claim(now.date().isoformat(), slot, job_id, stamp=stamp)
    if not run_id:
        return None
    began = time.monotonic()
    reader = reader or GmailReader(secrets['gmail'])
    data = reader.search(query=QUERY, limit=10)
    next_token = data.get('next_page_token')
    cursor = store.cursor()
    if cursor and next_token:
        # Always inspect the newest page, then advance the backlog across polls.
        # Already-notified unread mail cannot permanently hide page two.
        try:
            page = reader.search(query=QUERY, limit=10, page_token=cursor)
            data = {**data, 'messages': [*data.get('messages', []), *page.get('messages', [])]}
            next_token = page.get('next_page_token')
        except Exception:
            # Expired tokens or partial source errors restart from the head next cycle.
            # Do not log provider exception text, which can contain credentials.
            next_token = data.get('next_page_token')
    mail = select_messages(data.get('messages', []), activated, store.seen(stamp - 172800))
    if not mail:
        store.empty(run_id)
        store.cursor(next_token, write=True)
        return None
    from contextual_intelligence import group_mail, profile, recommendations, render_mail
    from server_assistant import calendar_read
    sources = {'correo': {**data, 'messages': mail}}
    failures = []
    try:
        sources['calendario'] = calendar_read(secrets['icloud'], 'today', now)
    except Exception:
        failures.append('calendario')
    snapshot = normalize(sources, failures, now, 'morning')
    grouped = group_mail(snapshot['mail'], store.contextual_memory())
    seen_facts = store.contextual_announced()
    grouped = [item for item in grouped if (item['thread_key'], item['semantic_hash']) not in seen_facts]
    if not grouped:
        store.empty(run_id)
        store.cursor(next_token, write=True)
        return None
    _, feedback, _ = store.context(now.date().isoformat())
    advice = recommendations(snapshot, grouped, now, profile(),
                             {row['item_id'] for row in feedback if row['action'] == 'reject'})
    lines = ['📧 *Novedades importantes*', '', *['• ' + render_mail(item) for item in grouped]]
    if advice:
        lines += ['', '📅 *Organización y recomendaciones*', *['• ' + item['text'] for item in advice[:3]]]
    if failures:
        lines.append('No pude consultar tu agenda; no puedo confirmar un hueco para estas diligencias.')
    if data.get('has_more'):
        lines.append('Quedan más correos por consultar; estas novedades pueden estar incompletas.')
    # A delayed poll must not announce after quiet hours begin or after five minutes of I/O.
    elapsed = time.monotonic() - began
    if elapsed > 300 or (now.timestamp() + elapsed >= now.replace(hour=23, minute=30, second=0).timestamp()):
        return None
    result = {'message': '\n'.join(lines), 'snapshot': snapshot, 'greeting': '', 'farewell': '',
              'metrics': {'mode': 'deterministic', 'attempts': 0},
              'recommendations': [item['id'] for item in advice[:3]],
              'communicated_events': [], 'communicated_mail': [identity for item in grouped for identity in item['member_ids']]}
    # Prepared alerts are never automatically re-emitted after an uncertain delivery.
    store.finish(run_id, result)
    store.cursor(next_token, write=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['scheduled'])
    parser.add_argument('--job-id', required=True)
    parser.add_argument('--db', default=DEFAULT_DB)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        from server_assistant import load_secrets
        result = scheduled(load_secrets(), MailAlertContext(args.db), args.job_id)
        if result:
            print(result['message'])
        return 0
    except Exception:
        # Cron may announce stderr; failures must not expose secrets or mail content.
        import syslog
        syslog.syslog(syslog.LOG_ERR, 'karen_mail_alerts: polling failed; inspect locally')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
