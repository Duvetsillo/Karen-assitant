from datetime import datetime
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server_daily as daily
import server_weather as weather


def forecast(**changes):
    base = dict(temperature_2m=27, apparent_temperature=28, precipitation_probability=5,
                precipitation=0, weather_code=1, uv_index=2, wind_gusts_10m=20)
    hourly = {'time': [f'2026-12-26T{h:02}:00' for h in range(24)]}
    for name, value in base.items():
        hourly[name] = [value] * 24
    for name, hours in changes.items():
        for hour, value in hours.items():
            hourly[name][hour] = value
    return {'hourly': hourly}


def at(hour):
    return datetime(2026, 12, 26, hour, tzinfo=daily.TZ)


class WeatherTests(unittest.TestCase):
    def test_rain_sun_and_mild(self):
        rainy = ' '.join(weather.describe(forecast(precipitation_probability={14: 70, 15: 80}), at(9)))
        self.assertIn('de 2 p. m. a 4 p. m.', rainy)
        self.assertIn('paraguas', rainy)
        self.assertNotIn('sombrero', rainy)
        self.assertIn('sombrero', ' '.join(weather.describe(forecast(uv_index={12: 8}), at(9))))
        self.assertIn('nada especial', ' '.join(weather.describe(forecast(), at(9))))

    def test_past_hours_do_not_count(self):
        data = forecast(precipitation_probability={10: 90}, uv_index={12: 9})
        self.assertIn('nada especial', ' '.join(weather.describe(data, at(15))))

    def test_storm_and_noon_labels(self):
        self.assertIn('tormentas', ' '.join(weather.describe(forecast(weather_code={16: 95}), at(9))))
        self.assertEqual(weather.spans([11, 12]), 'de 11 a. m. a 1 p. m.')

    def test_load_rounds_location_and_survives_failure(self):
        seen = []
        def opener(url, timeout):
            seen.append(url)
            return io.BytesIO(json.dumps(forecast()).encode())
        def broken(url, timeout):
            raise OSError
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'c.json'
            self.assertEqual(weather.load('morning', at(9), path, opener), [])
            path.write_text('{"latitude": 12.34567, "longitude": -65.43219}')
            self.assertTrue(weather.load('morning', at(9), path, opener))
            self.assertIn('latitude=12.3&longitude=-65.4&', seen[0])
            waits = []
            self.assertEqual(weather.load('morning', at(9), path, broken, waits.append), weather.UNAVAILABLE)
            self.assertEqual(waits, [15, 45])
            answers = [broken, opener]
            recovered = weather.load('morning', at(9), path,
                                     lambda url, timeout: answers.pop(0)(url, timeout), waits.append)
            self.assertNotEqual(recovered, weather.UNAVAILABLE)
            self.assertEqual(weather.load('night', at(22), path, opener), [])

    def test_briefing_section(self):
        data = {'calendario': {'events': []}, 'correo': {'messages': []}}
        args = (data, [], at(9), 'morning')
        with_it = daily.build(*args, session=False, weather=['Lluvia probable.'])['message']
        self.assertIn('🌤️ *Clima de hoy*\n• Lluvia probable.', with_it)
        self.assertNotIn('Clima', daily.build(*args, session=False)['message'])


if __name__ == '__main__':
    unittest.main()
