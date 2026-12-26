"""Pronóstico para los resúmenes diarios. Solo envía coordenadas redondeadas de la ciudad."""
from datetime import datetime
import json
import math
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import urlopen

CONFIG = Path('/etc/karen-weather/config.json')
API = 'https://api.open-meteo.com/v1/forecast'
FIELDS = ('temperature_2m', 'apparent_temperature', 'precipitation_probability',
          'precipitation', 'weather_code', 'uv_index', 'wind_gusts_10m')
LOCATION = Path('/var/lib/karen/lugares/ubicacion.json')
LAST_HOUR = 22
RETRY_WAITS = (15, 45)  # El servicio gratuito a veces responde 503 por saturación.
UNAVAILABLE = ['No pude consultar el pronóstico; míralo antes de salir.']


def located(config, now, path=LOCATION):
    """Si está lejos de casa y se sabe hace poco, usa la zona donde está; fetch redondea a unos 11 km."""
    try:
        point = json.loads(Path(path).read_text(encoding='utf-8'))
        lat, lon = float(point['lat']), float(point['lon'])
        away = 111 * math.hypot(lat - config['latitude'], (lon - config['longitude']) * math.cos(math.radians(lat)))
        if 0 <= now.timestamp() - point['at'] <= 6 * 3600 and away > 15:
            return {'place': 'Donde estás ahora', 'latitude': lat, 'longitude': lon}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return config


def fetch(config, opener=urlopen):
    query = urlencode({'latitude': round(float(config['latitude']), 1),
                       'longitude': round(float(config['longitude']), 1),
                       'hourly': ','.join(FIELDS), 'timezone': 'America/Santo_Domingo',
                       'forecast_days': 1})
    with opener(API + '?' + query, timeout=8) as response:
        return json.loads(response.read(200_000))


def clock(hour):
    return f"{hour % 12 or 12} {'a. m.' if hour % 24 < 12 else 'p. m.'}"


def spans(hours):
    result = []
    for hour in hours:
        if result and hour == result[-1][1]:
            result[-1][1] = hour + 1
        else:
            result.append([hour, hour + 1])
    return ' y '.join(f'de {clock(a)} a {clock(b)}' for a, b in result[:3])


def describe(data, now, place=''):
    hourly = data['hourly']
    rows = []
    for index, stamp in enumerate(hourly['time']):
        at = datetime.fromisoformat(stamp)
        if at.date() == now.date() and now.hour <= at.hour <= LAST_HOUR:
            row = {name: float(hourly[name][index]) for name in FIELDS}
            rows.append({'hour': at.hour, **row})
    if not rows:
        raise ValueError('Pronóstico sin horas de hoy.')
    top = lambda name: max(row[name] for row in rows)
    low, high = min(row['temperature_2m'] for row in rows), top('temperature_2m')
    rain = top('precipitation_probability')
    storm = top('weather_code') >= 95
    uv, heat, gusts = top('uv_index'), top('apparent_temperature'), top('wind_gusts_10m')
    wet = [row['hour'] for row in rows if row['precipitation_probability'] >= 50]
    lines = [(place + ': ' if place else '') + f'entre {low:.0f} y {high:.0f} °C'
             + (f'; se sentirá como {heat:.0f} °C' if heat >= high + 2 else '') + '.']
    if storm:
        lines.append(f'Posibles tormentas; lluvia hasta {rain:.0f} %' + (f', sobre todo {spans(wet)}.' if wet else '.'))
    elif wet:
        lines.append(f'Lluvia probable {spans(wet)} (hasta {rain:.0f} %).')
    elif rain >= 25:
        lines.append(f'Puede caer algún chubasco ({rain:.0f} %).')
    else:
        lines.append(f'Lluvia poco probable ({rain:.0f} %).')
    carry = []
    if wet or storm:
        carry.append('paraguas')
    if uv >= 6:
        sunny = [row['hour'] for row in rows if row['uv_index'] >= 6]
        carry += ['sombrero', f'protector solar (sol fuerte {spans(sunny)})']
    if heat >= 33:
        carry.append('agua')
    if carry:
        lines.append('Si sales, lleva ' + (', '.join(carry[:-1]) + ' y ' if carry[1:] else '') + carry[-1] + '.')
    else:
        lines.append('Si sales, no necesitas llevar nada especial.')
    if gusts >= 45:
        lines.append(f'Viento fuerte, con ráfagas de hasta {gusts:.0f} km/h.')
    return lines


def load(slot, now, path=CONFIG, opener=urlopen, sleep=time.sleep):
    """Nunca lanza: un fallo del clima no puede impedir el resumen."""
    if slot == 'night' or not Path(path).is_file():
        return []
    try:
        config = located(json.loads(Path(path).read_text(encoding='utf-8')), now)
        for wait in (*RETRY_WAITS, None):
            try:
                return describe(fetch(config, opener), now, str(config.get('place', ''))[:40])
            except (OSError, ValueError):
                if wait is None:
                    raise
                sleep(wait)
    except Exception:
        return list(UNAVAILABLE)
