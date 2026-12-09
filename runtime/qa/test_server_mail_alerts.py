"""Synthetic mail and scheduling tests; no accounts, messages or production writes."""
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server_daily as daily
import server_mail_alerts as alerts

NOW = datetime(2026, 12, 8, 10, tzinfo=daily.TZ)


def mail(identity='a1', **changes):
    return dict({'id': identity, 'subject': 'Entrevista Proyecto Orion', 'body': 'Confirma tu asistencia.',
                 'labels': ['IMPORTANT', 'UNREAD'], 'received_at_ms': str(int(NOW.timestamp() * 1000)),
                 'bulk': False}, **changes)


class AlertTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'existing.sqlite'
        sqlite3.connect(self.path).close()
        self.store = alerts.MailAlertContext(self.path)
        self.store.activate(NOW.timestamp() - 60)

    def tearDown(self):
        self.temp.cleanup()

    def reader(self, messages):
        return Mock(search=Mock(return_value={'messages': messages, 'has_more': False}))

    def test_new_important_mail_and_prepared_delivery_do_not_repeat(self):
        reader = self.reader([mail()])
        result = alerts.scheduled({}, self.store, 'job', NOW, reader)
        self.assertIn('Entrevista Proyecto Orion', result['message'])
        self.assertEqual(result['metrics']['attempts'], 0)
        self.assertIsNone(alerts.scheduled({}, self.store, 'job', NOW, reader))
        self.assertIsNone(alerts.scheduled({}, self.store, 'job', NOW + timedelta(minutes=5), reader))

    def test_activation_survives_restart_and_excludes_backlog_bulk_and_normal_mail(self):
        self.store.activate(NOW.timestamp() + 99)
        activated = alerts.MailAlertContext(self.path).activation()
        values = [mail('old', received_at_ms=str(int((activated - 1) * 1000))),
                  mail('bulk', bulk=True), mail('normal', labels=['UNREAD'], subject='Un saludo'),
                  mail('missing', received_at_ms=''), mail('read', labels=['IMPORTANT'])]
        self.assertEqual(alerts.select_messages(values, activated, set()), [])
        self.assertEqual(len(alerts.select_messages([mail(bulk=True, labels=['STARRED', 'UNREAD'])], activated, set())), 1)

    def test_quiet_hours_do_not_query_or_claim_and_empty_poll_has_no_message(self):
        reader = self.reader([])
        for hour, minute in [(0, 0), (6, 59), (23, 30), (23, 59)]:
            self.assertIsNone(alerts.scheduled({}, self.store, 'job', NOW.replace(hour=hour, minute=minute), reader))
        reader.search.assert_not_called()
        self.assertIsNone(alerts.scheduled({}, self.store, 'job', NOW, reader))
        self.assertEqual(reader.search.call_count, 1)

    def test_only_confirmed_alerts_suppress_daily_mail_and_do_not_replace_greetings(self):
        result = alerts.scheduled({}, self.store, 'job', NOW, self.reader([mail()]))
        day = NOW.date().isoformat()
        self.assertEqual(self.store.context(day)[0], [])
        with self.store.connect() as db:
            db.execute("UPDATE karen_daily_runs SET state='delivered'")
        history, feedback, recent = self.store.context(day)
        self.assertEqual(recent, [])
        summary = daily.build({'correo': {'messages': [mail()]}, 'calendario': {'events': []}},
                              [], NOW, 'morning', history, feedback, session=False)
        self.assertEqual(summary['communicated_mail'], [])

    def test_later_poll_receipt_cannot_confirm_previous_ambiguous_alert(self):
        alerts.scheduled({}, self.store, 'job', NOW, self.reader([mail()]))
        with self.store.connect() as db:
            db.execute('CREATE TABLE cron_jobs (job_id TEXT, state_json TEXT)')
            db.execute('INSERT INTO cron_jobs VALUES (?,?)', ('job', json.dumps({
                'lastRunAtMs': (NOW.timestamp() + 300) * 1000, 'lastDeliveryStatus': 'delivered'})))
        self.store.reconcile()
        self.assertEqual(self.store.context(NOW.date().isoformat())[0], [])

    def test_unread_head_does_not_hide_later_pages_or_new_arrivals(self):
        reader = self.reader([])
        reader.search.side_effect = [
            {'messages': [mail('a1')], 'has_more': True, 'next_page_token': 'page-two'},
            {'messages': [mail('a2'), mail('a1')], 'has_more': True, 'next_page_token': 'page-two'},
            {'messages': [mail('b1')], 'has_more': False, 'next_page_token': None}]
        first = alerts.scheduled({}, self.store, 'job', NOW, reader)
        second = alerts.scheduled({}, self.store, 'job', NOW + timedelta(minutes=5), reader)
        self.assertEqual(first['communicated_mail'], ['a1'])
        self.assertEqual(set(second['communicated_mail']), {'a2', 'b1'})
        self.assertEqual(reader.search.call_args.kwargs['page_token'], 'page-two')
        self.assertIsNone(self.store.cursor())

    def test_summary_advice_is_grounded_and_night_excludes_routine_and_undated_mail(self):
        events = [{'id': 'e1', 'title': 'Entrevista Proyecto Orion',
                   'start': '2026-12-08T16:00:00-04:00', 'end': '2026-12-08T17:00:00-04:00'}]
        source = {'calendario': {'events': events}, 'correo': {'messages': [mail()]}}
        result = daily.build(source, [], NOW, 'morning', session=False)
        self.assertIn('Reserva preparación', result['message'])
        self.assertIn('podría estar relacionado', result['message'])
        self.assertIn('Entrevista Proyecto Orion', result['message'])
        result = daily.build(source, [], NOW.replace(hour=23, minute=30), 'night', session=False)
        self.assertEqual(result['communicated_mail'], [])
        self.assertEqual(result['recommendations'], [])

    def test_regular_activity_preparation_is_future_only_and_mail_fallback_has_a_reference(self):
        source = {'calendario': {'events': [{'id': 'meal', 'title': 'Cocinar',
            'start': '2026-12-08T16:00:00-04:00', 'end': '2026-12-08T17:00:00-04:00'}]},
            'correo': {'messages': [mail(subject='Información general', body='Un mensaje sin plazo.')]}}
        result = daily.build(source, [], NOW, 'morning', session=False)
        self.assertIn('Revisa ingredientes', result['message'])
        self.assertNotIn('correo importante número 1', result['message'])
        self.assertIn('Información general', result['message'])
        late = daily.build({'calendario': source['calendario'], 'correo': {'messages': []}},
                           [], NOW.replace(hour=18), 'midday', session=False)
        self.assertEqual(late['recommendations'], [])


if __name__ == '__main__':
    unittest.main()
