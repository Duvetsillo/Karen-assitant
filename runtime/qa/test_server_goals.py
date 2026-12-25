import datetime
import sys
import types
import unittest

sys.modules.setdefault('fcntl', types.ModuleType('fcntl'))
import server_goals as g

METAS = [{'n': 1, 'nombre': 'Universidad'}, {'n': 2, 'nombre': 'Guitarra'}]


def hora(dia, h, m=0):
    return datetime.datetime(2027, 1, dia, h, m, tzinfo=g.ZONA)


class GoalsTests(unittest.TestCase):
    def test_asks_once_each_sunday_and_retries_failures(self):
        estado, enviados, falla = {}, [], [True]

        def envio(texto):
            if falla and falla.pop():
                return False
            enviados.append(texto)
            return True
        ahora = datetime.datetime(2027, 1, 1, tzinfo=g.ZONA)
        while ahora.year == 2027:
            g.repartir(METAS, ahora, dict(estado), {}, estado.update, envio)
            ahora += datetime.timedelta(minutes=20)
        self.assertEqual(len(enviados), 52)
        self.assertEqual(estado['2027-01-03'], '2027-01-03T18:20:00-04:00')
        self.assertTrue(all(datetime.date.fromisoformat(d).weekday() == 6 for d in estado))

    def test_outside_sunday_evening_nothing_is_sent(self):
        for cuando in (hora(3, 17, 59), hora(3, 22), hora(4, 18), hora(2, 18)):
            self.assertFalse(g.repartir(METAS, cuando, {}, {}, self.fail, self.fail))

    def test_nudges_only_the_goal_stalled_for_three_answered_weeks(self):
        avance = {f'2027-01-{d:02}': {'1': 'x'} for d in (3, 10, 17)}
        hechas = dict.fromkeys(avance, 'x')
        texto = g.pregunta(METAS, hechas, avance, datetime.date(2027, 1, 24))
        self.assertIn('👀', texto)
        self.assertIn('«Guitarra»', texto)
        self.assertNotIn('«Universidad»', texto)
        del avance['2027-01-03']
        self.assertNotIn('👀', g.pregunta(METAS, hechas, avance, datetime.date(2027, 1, 24)))

    def test_mentions_an_unanswered_week(self):
        dia = datetime.date(2027, 1, 10)
        self.assertIn('en visto', g.pregunta(METAS, {'2027-01-03': 'x'}, {}, dia))
        self.assertNotIn('en visto', g.pregunta(METAS, {'2027-01-03': 'x'}, {'2027-01-03': {}}, dia))
        self.assertNotIn('en visto', g.pregunta(METAS, {}, {}, dia))


if __name__ == '__main__':
    unittest.main()
