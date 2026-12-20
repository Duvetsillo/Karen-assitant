import json
"""Focused synthetic contracts; no personal profile, external accounts or delivery."""
from datetime import timedelta
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import contextual_intelligence as ci
import server_daily as daily
import server_mail_alerts as alerts
from qa.test_server_daily import NOW, event, sources

GEO = {'timezone': 'America/Santo_Domingo', 'places': [
    {'name': 'Courier Fixture', 'match': ['Courier Fixture', 'Sucursal Prueba'],
     'services': ['courier'], 'visit_minutes': 15},
    {'name': 'Tienda A', 'services': ['quick_shop', 'cash'], 'priority': {'cash': 20}},
    {'name': 'Tienda B', 'services': ['cash', 'bhd', 'altice'], 'priority': {'cash': 0}}]}


def package(identity='m1', body=None):
    return {'id': identity, 'thread_id': 'fixture-thread', 'subject': 'Paquete disponible',
            'body': body or 'Courier Fixture Sucursal Prueba: disponible para retiro. Guía: ZZ1234567890. Peso 2 lb. Plazo 30 días.'}


class ContextualTests(unittest.TestCase):
    def test_conversation_context_is_read_only_and_honest_about_capabilities(self):
        with tempfile.TemporaryDirectory() as folder:
            missing = Path(folder) / 'never-create.sqlite'
            context = ci.conversation_context(sources([], [package()]), [], NOW,
                                              db_path=missing, geography=GEO)
            self.assertFalse(missing.exists())
            self.assertFalse(context['related_memory_available'])
            self.assertFalse(context['capabilities']['calendar_write'])
            self.assertFalse(context['capabilities']['food_search'])
            self.assertIn('disponible para retiro', context['mail'][0]['summary'])
            self.assertTrue(context['calendar_complete'])
            self.assertIn('08:00–08:15', context['recommendations'][0]['text'])
            partial = ci.conversation_context({'correo': {'messages': [package()]}}, ['calendario'],
                                             NOW, db_path=missing, geography=GEO)
            self.assertFalse(partial['calendar_complete'])
            self.assertNotIn('Hay un hueco', str(partial['recommendations']))

    def test_rejection_survives_next_day(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'state.sqlite'
            sqlite3.connect(path).close()
            store = daily.DailyContext(path)
            store.feedback('2026-12-03', 'pickup:fixture', 'reject')
            self.assertEqual(store.context('2026-12-04')[1][0]['item_id'], 'pickup:fixture')

    def test_pickup_has_claim_details_and_specific_short_slot(self):
        result = daily.build(sources([], [package()]), [], NOW, 'morning', session=False, geography=GEO)
        message = result['message']
        for value in ['disponible para retiro', 'ZZ1234567890', '2 lb', '30 días', '08:00–08:15', '¿lo reservo?']:
            self.assertIn(value, message)
        self.assertNotIn('Extracto', message)
        self.assertNotIn('Alexa', message)

    def test_related_mail_group_and_semantic_repeat(self):
        first = daily.build(sources([], [package(), package('m2')]), [], NOW, 'morning',
                            session=False, geography=GEO)
        self.assertEqual(first['communicated_mail'], ['m1', 'm2'])
        self.assertEqual(first['message'].count('Peso reportado:'), 1)
        self.assertIn('Relacionado', first['message'])
        second = daily.build(sources([], [package('m3')]), [], NOW.replace(hour=13), 'midday',
                             history=[first], session=False, geography=GEO)
        self.assertEqual(second['communicated_mail'], [])
        self.assertNotIn('¿lo reservo?', second['message'])

    def test_status_transition_is_new_and_never_confirms_personal_receipt(self):
        old = ci.interpret(package(body='Guía: ZZ1234567890. Entregado por transportista.'))
        current = ci.group_mail([ci.interpret(package())], [old])[0]
        self.assertNotEqual(old['semantic_hash'], current['semantic_hash'])
        self.assertTrue(current['related'])
        self.assertIn('falta confirmar', ci.render_mail(ci.group_mail([old])[0]))

    def test_conflict_moves_only_flexible_proposal_and_preserves_sources(self):
        data = sources([event('Gimnasio', '09:00', '10:00'), event('Examen', '09:30', '11:00', 'exam')])
        result = daily.build(data, [], NOW, 'morning', session=False, geography=GEO)
        self.assertIn('Propongo mover «Gimnasio» a 08:00–09:00', result['message'])
        self.assertIn('Examen: 09:30–11:00', result['message'])
        self.assertIn('Gimnasio: 09:00–10:00', result['message'])

    def test_incomplete_calendar_and_unknown_end_never_give_false_slot(self):
        data = sources([], [package()])
        data['calendario']['has_more'] = True
        result = daily.build(data, [], NOW, 'morning', session=False, geography=GEO)
        self.assertNotIn('Hay un hueco', result['message'])
        snap = daily.normalize(sources([event('Sin fin', '08:00', None)]), [], NOW, 'morning')
        self.assertIsNone(ci.free_slot(snap['events'], NOW, 15))

    def test_buffer_prevents_slot_touching_commitment(self):
        snap = daily.normalize(sources([event('Examen', '08:10', '09:00')]), [], NOW, 'morning')
        slot = ci.free_slot(snap['events'], NOW, 15)
        self.assertEqual(slot[0].strftime('%H:%M'), '09:05')

    def test_geography_cash_bhd_and_altice_grouped(self):
        snap = daily.normalize(sources([event('Retirar efectivo BHD y pagar Altice')]), [], NOW, 'morning')
        advice = ci.recommendations(snap, [], NOW, GEO)
        self.assertEqual(len(advice), 1)
        self.assertIn('Tienda B', advice[0]['text'])
        self.assertIn('combinar', advice[0]['text'])
        self.assertEqual(ci.destination('cash', GEO)['name'], 'Tienda B')
        self.assertEqual(ci.destination('quick_shop', GEO)['name'], 'Tienda A')

    def test_branch_must_match_and_negated_pickup_is_not_ready(self):
        snap = daily.normalize(sources([], [package(body='Otra sucursal: disponible para retiro.')]), [], NOW, 'morning')
        self.assertEqual(ci.recommendations(snap, ci.group_mail(snap['mail']), NOW, GEO), [])
        self.assertNotEqual(ci.interpret(package(body='No está disponible para retiro.'))['status'], 'pickup')

    def test_food_no_fake_search_price_or_hunger_inference(self):
        self.assertEqual(ci.food_offers()['offers'], [])
        result = ci.food_offers(no_cooking_time=True)
        self.assertEqual(result['offers'], [])
        self.assertIn('no puedo verificar', result['reason'])

    def test_persistent_pending_only_explicit_completion(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'existing.sqlite'
            sqlite3.connect(path).close()
            store = daily.DailyContext(path)
            result = daily.build(sources([], [package()]), [], NOW, 'morning', session=False, geography=GEO)
            run = store.claim('2026-12-03', 'morning', 'fixture')
            store.finish(run, result)
            store = daily.DailyContext(path)
            memory = store.contextual_memory()
            self.assertEqual(len(memory), 1)
            pending = daily.build(sources(), [], NOW, 'morning', memory=memory, session=False, geography=GEO)
            self.assertIn('falta tu confirmación de resolución', pending['message'])
            followup_run = store.claim('2026-12-04', 'morning', 'followup', stamp=NOW.timestamp())
            store.finish(followup_run, pending)
            self.assertEqual(store.briefing_announced(), {})
            with store.connect() as db:
                db.execute('CREATE TABLE cron_jobs(job_id, state_json)')
                db.execute('INSERT INTO cron_jobs VALUES (?,?)', ('followup', json.dumps({
                    'lastRunAtMs': int(NOW.timestamp() * 1000), 'lastDeliveryStatus': 'delivered',
                })))
            store.reconcile()
            announced = store.briefing_announced()
            self.assertEqual(announced, {memory[0]['thread_key']: memory[0]['semantic_hash']})
            repeat = daily.build(sources(), [], NOW, 'morning', memory=memory,
                                 session=False, geography=GEO, announced=announced)
            self.assertNotIn('falta tu confirmación de resolución', repeat['message'])
            store.feedback('2026-12-03', 'thread:' + memory[0]['thread_key'], 'complete')
            self.assertEqual(store.contextual_memory(), [])

    def test_rejected_pickup_not_repeated(self):
        first = daily.build(sources([], [package()]), [], NOW, 'morning', session=False, geography=GEO)
        second = daily.build(sources([], [package()]), [], NOW, 'morning', session=False, geography=GEO,
                             feedback=[{'item_id': first['recommendations'][0], 'action': 'reject'}])
        self.assertNotIn('¿lo reservo?', second['message'])

    def test_monitor_queries_calendar_and_suppresses_equivalent_new_message(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'existing.sqlite'
            sqlite3.connect(path).close()
            store = alerts.MailAlertContext(path)
            store.activate(NOW.timestamp() - 60)
            reader = Mock()
            raw = {**package(), 'received_at_ms': str(int(NOW.timestamp() * 1000)), 'labels': ['UNREAD', 'IMPORTANT']}
            reader.search.return_value = {'messages': [raw]}
            with patch('server_assistant.calendar_read', return_value={'events': []}) as calendar, patch.object(ci, 'profile', return_value=GEO):
                first = alerts.scheduled({'icloud': {}}, store, 'fixture', NOW, reader)
                self.assertIn('08:00–08:15', first['message'])
                calendar.assert_called_once()
                reader.search.return_value = {'messages': [{**raw, 'id': 'm2'}]}
                self.assertIsNone(alerts.scheduled({'icloud': {}}, store, 'fixture', NOW + timedelta(minutes=5), reader))


if __name__ == '__main__':
    unittest.main()
