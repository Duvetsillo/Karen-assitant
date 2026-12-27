from datetime import datetime
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server_places as places
import server_weather as weather

HOME, OTHER, SHOP = (10.0, -60.0), (10.05, -60.0), (10.1, -60.0)


def t(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute, tzinfo=places.ZONA).timestamp()


def fix(at, where, acc=15):
    return {'at': at, 'lat': where[0], 'lon': where[1], 'acc': acc}


class PlacesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.dir, self.sent = Path(self.tmp.name), []
        self.mine(lugares=[{'nombre': 'Casa', 'tipo': 'casa', 'lat': 10.0, 'lon': -60.0}])

    def mine(self, **data):
        places.escribir(self.dir, 'lugares.json', data)

    def go(self, point, now=None, pending=lambda: []):
        return places.pasada(self.dir, now or point['at'] + 30, lambda: point, lambda m: self.sent.append(m) or True, pending)

    def rows(self):
        db = sqlite3.connect(self.dir / 'recorrido.sqlite')
        try:
            return db.execute('SELECT count(*) FROM puntos').fetchone()[0]
        finally:
            db.close()

    def visit(self, day, where):
        self.go(fix(t(day, 15), where))
        self.go(fix(t(day, 16), HOME))

    def test_asks_after_three_days_once_and_without_coordinates(self):
        self.visit(1, OTHER); self.visit(2, OTHER)
        self.assertEqual(self.sent, [])
        self.visit(3, OTHER)
        self.assertEqual(len(self.sent), 1)
        self.assertIn('de 3:00 p. m. a 4:00 p. m.', self.sent[0])
        self.assertNotIn('10.', self.sent[0])
        self.visit(4, OTHER)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(json.loads((self.dir / 'pregunta.json').read_text())['lat'], 10.05)

    def test_ignored_named_and_silent_places_are_not_asked(self):
        self.mine(ignorados=[{'lat': 10.05, 'lon': -60.0}], lugares=[{'nombre': 'S', 'tipo': 'otro', 'lat': 10.1, 'lon': -60.0},
                                                                    {'nombre': 'Casa', 'tipo': 'casa', 'lat': 10.0, 'lon': -60.0}])
        for day in (1, 2, 3):
            self.visit(day, OTHER); self.visit(day, SHOP)
        self.assertEqual(self.sent, [])
        gap = [fix(t(1, 8), (10.2, -60.0)), fix(t(1, 20), HOME)]
        self.assertEqual(places.visitas(gap), [])

    def test_courier_only_when_near_fresh_and_waiting_once_a_day(self):
        self.mine(lugares=[{'nombre': 'Courier X', 'tipo': 'courier', 'lat': 10.1, 'lon': -60.0}])
        self.go(fix(t(5, 11), SHOP), pending=lambda: [])
        self.go(fix(t(5, 11, 5), OTHER), pending=lambda: ['Paquete'])
        self.go(fix(t(5, 11, 10), SHOP), now=t(5, 12), pending=lambda: ['Paquete'])
        self.assertEqual(self.sent, [])
        self.go(fix(t(5, 13), SHOP), pending=lambda: ['Paquete']); self.go(fix(t(5, 13, 5), SHOP), pending=lambda: ['Paquete'])
        self.assertEqual(len(self.sent), 1)
        self.assertIn('Courier X', self.sent[0])

    def test_courier_next_door_stays_quiet_at_home(self):
        self.mine(lugares=[{'nombre': 'Casa', 'tipo': 'casa', 'lat': 10.0, 'lon': -60.0}, {'nombre': 'Courier X', 'tipo': 'courier', 'lat': 10.002, 'lon': -60.0}])
        self.go(fix(t(5, 11), HOME), pending=lambda: ['Paquete'])
        self.assertEqual(self.sent, [])
        self.go(fix(t(5, 12), (10.0025, -60.0)), pending=lambda: ['Paquete'])
        self.assertEqual(len(self.sent), 1)

    def test_retention_pause_and_erase(self):
        self.go(fix(t(1, 9), HOME)); self.go(fix(t(1, 9) + 31 * 86400, HOME))
        self.assertEqual(self.rows(), 1)
        now = t(1, 9) + 31 * 86400 + 60
        self.mine(borrar_antes=now)
        self.assertEqual(self.go(fix(now - 60, HOME), now=now + 5), 'borrado')
        self.assertEqual((self.rows(), (self.dir / 'ubicacion.json').exists()), (0, False))
        self.mine(pausado=True)
        def never():
            raise AssertionError('no debe mirar')
        self.assertEqual(places.pasada(self.dir, now + 90, never, None), 'pausado')

    def test_invalid_points_are_rejected(self):
        for bad in ({'lat': 95}, {'lon': float('nan')}, {'at': 9e12}, {'acc': -1}):
            with self.assertRaises(ValueError):
                places.valida({**fix(1000, HOME), **bad}, 2000)

    def test_weather_follows_him_only_when_far_and_recent(self):
        now = datetime(2026, 12, 5, 13, tzinfo=places.ZONA)
        base = {'place': 'Mi ciudad', 'latitude': 10.0, 'longitude': -60.0}
        file = self.dir / 'ubicacion.json'
        for point, moved in ((fix(now.timestamp() - 600, (10.95, -60.04)), True), (fix(now.timestamp() - 600, OTHER), False),
                             (fix(now.timestamp() - 90000, (11, -60)), False)):
            file.write_text(json.dumps(point))
            self.assertEqual(weather.located(base, now, file)['place'] != 'Mi ciudad', moved)
        file.write_text('roto')
        self.assertEqual(weather.located(base, now, file), base)


if __name__ == '__main__':
    unittest.main()
