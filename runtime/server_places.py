"""Lugares del dueño: recoge la última ubicación de su iPhone, pregunta por sitios repetidos y avisa cerca del courier.

Uso: lugares.py run | probe
Lee Home Assistant con una llave que solo devuelve un punto. Ningún mensaje lleva coordenadas.
karen-places escribe lugares.json; este programa escribe todo lo demás.
"""
from contextlib import closing
import datetime
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from zoneinfo import ZoneInfo

CARPETA = Path('/var/lib/karen/lugares')
LLAVE = Path('/etc/karen-lugares')
OPENCLAW = '/var/lib/karen/.openclaw/state/openclaw.sqlite'
ZONA = ZoneInfo('America/Santo_Domingo')
DIAS = 'lunes martes miércoles jueves viernes sábado domingo'.split()
RETENCION = 30 * 86400
CERCA, VISITA, SILENCIO, VECES = 150, 600, 6 * 3600, 3


def metros(a, b):
    lat1, lat2 = math.radians(a['lat']), math.radians(b['lat'])
    h = (math.sin((lat2 - lat1) / 2) ** 2 +
         math.cos(lat1) * math.cos(lat2) * math.sin(math.radians(b['lon'] - a['lon']) / 2) ** 2)
    return 12742000 * math.asin(math.sqrt(min(1, h)))


def leer(carpeta, nombre, falta):
    archivo = Path(carpeta) / nombre
    return json.loads(archivo.read_text(encoding='utf-8')) if archivo.exists() else falta


def escribir(carpeta, nombre, datos):
    temporal = Path(carpeta) / (nombre + '.nuevo')
    temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding='utf-8')
    os.replace(temporal, Path(carpeta) / nombre)


def recoger():
    destino = json.loads((LLAVE / 'config.json').read_text())['destino']
    r = subprocess.run(['ssh', '-F', '/dev/null', '-T', '-i', str(LLAVE / 'llave'), '-o', 'BatchMode=yes',
                        '-o', 'IdentitiesOnly=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=8',
                        '-o', 'UserKnownHostsFile=' + str(LLAVE / 'known_hosts'), destino],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
    if r.returncode:
        raise OSError('Home Assistant no entregó la ubicación')
    return json.loads(r.stdout)


def valida(punto, ahora):
    p = {k: float(punto[k]) for k in ('at', 'lat', 'lon', 'acc')}
    if not (all(map(math.isfinite, p.values())) and -90 <= p['lat'] <= 90 and -180 <= p['lon'] <= 180
            and p['acc'] >= 0 and 0 < p['at'] <= ahora + 300):
        raise ValueError('Ubicación no válida')
    return p


def visitas(puntos):
    """Paradas de al menos 10 minutos. Un silencio largo del teléfono no cuenta como estancia."""
    grupos = []
    for p in puntos:
        if p['acc'] > 200:
            continue
        if grupos and metros(grupos[-1]['centro'], p) <= CERCA:
            grupos[-1]['fin'] = p['at']
        else:
            if grupos and p['at'] - grupos[-1]['fin'] <= SILENCIO:
                grupos[-1]['fin'] = p['at']
            grupos.append({'centro': p, 'inicio': p['at'], 'fin': p['at']})
    return [g for g in grupos if g['fin'] - g['inicio'] >= VISITA]


def repetido(paradas, conocidos):
    """El sitio sin nombre visitado en más días distintos, si son al menos tres."""
    sitios = []
    for v in paradas:
        if any(metros(v['centro'], c) <= CERCA + 50 for c in conocidos):
            continue
        sitio = next((s for s in sitios if metros(s[0]['centro'], v['centro']) <= CERCA), None)
        sitio.append(v) if sitio else sitios.append([v])
    dia = lambda v: datetime.datetime.fromtimestamp(v['inicio'], ZONA).date()
    sitios = [s for s in sitios if len({dia(v) for v in s}) >= VECES]
    return max(sitios, key=lambda s: len({dia(v) for v in s}), default=None)


def hora(t):
    d = datetime.datetime.fromtimestamp(t, ZONA)
    return f"{d.hour % 12 or 12}:{d.minute:02} {'a. m.' if d.hour < 12 else 'p. m.'}"


def pregunta(sitio):
    cuando = [f"• {DIAS[datetime.datetime.fromtimestamp(v['inicio'], ZONA).weekday()]} "
              f"{datetime.datetime.fromtimestamp(v['inicio'], ZONA):%d/%m}, de {hora(v['inicio'])} a {hora(v['fin'])}"
              for v in sitio[-3:]]
    return '\n'.join(['📍 Has ido varias veces a un sitio que no conozco:', *cuando, '',
                      '¿Qué es ese sitio? Contéstame «es el supermercado», o «ignóralo» y no pregunto más.'])


def paquetes(base=OPENCLAW):
    with closing(sqlite3.connect('file:' + str(base) + '?mode=ro', uri=True, timeout=5)) as db:
        filas = [json.loads(f[0]) for f in db.execute("SELECT item_json FROM karen_contextual_threads WHERE state='pending'")]
    return [f['subject'] for f in filas if f.get('status') == 'pickup']


def pasada(carpeta, ahora, traer, enviar, pendientes=paquetes):
    carpeta = Path(carpeta)
    mios = leer(carpeta, 'lugares.json', {})
    actual = carpeta / 'ubicacion.json'
    with closing(sqlite3.connect(carpeta / 'recorrido.sqlite')) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS puntos (at REAL PRIMARY KEY, lat REAL, lon REAL, acc REAL)')
        db.execute('CREATE TABLE IF NOT EXISTS avisos (clave TEXT PRIMARY KEY, at REAL)')
        db.execute('PRAGMA secure_delete=ON')
        borrar = float(mios.get('borrar_antes') or 0)
        db.execute('DELETE FROM puntos WHERE at < ? OR at <= ?', (ahora - RETENCION, borrar))
        db.execute('DELETE FROM avisos WHERE at < ?', (ahora - RETENCION,))
        if mios.get('pausado'):
            actual.unlink(missing_ok=True)
            return 'pausado'
        p = valida(traer(), ahora)
        if p['at'] <= borrar:
            actual.unlink(missing_ok=True)
            return 'borrado'
        nuevo = db.execute('INSERT OR IGNORE INTO puntos VALUES (?,?,?,?)', (p['at'], p['lat'], p['lon'], p['acc'])).rowcount
        escribir(carpeta, 'ubicacion.json', p)
        hoy = datetime.datetime.fromtimestamp(ahora, ZONA)
        dicho = lambda clave: db.execute('SELECT 1 FROM avisos WHERE clave=?', (clave,)).fetchone()
        def avisar(clave, texto):
            if dicho(clave) or not enviar(texto):
                return False
            db.execute('INSERT INTO avisos VALUES (?,?)', (clave, ahora))
            return True
        lugares = mios.get('lugares', [])
        # Con el courier a la vuelta de la esquina, estar en casa no es pasar cerca.
        en_casa = any(c.get('tipo') == 'casa' and metros(c, p) <= CERCA for c in lugares[:1])
        if ahora - p['at'] <= 900 and p['acc'] <= 200 and not en_casa:
            courier = next((c for c in lugares if c.get('tipo') == 'courier' and metros(c, p) <= 400), None)
            clave = f"courier:{hoy.date()}:{courier['nombre']}" if courier else ''
            if courier and not dicho(clave):
                espera = pendientes()
                if espera:
                    avisar(clave, f"📦 Estás cerca de {courier['nombre']} y tienes algo que figura listo para retirar:\n" +
                           '\n'.join('• ' + str(s)[:120] for s in espera[:3]) + '\nSi ya lo buscaste, no me hagas caso.')
        # Una pregunta al día como mucho, y nunca de noche.
        clave = f'pregunta:{hoy.date()}'
        if 10 <= hoy.hour < 21 and not dicho(clave):
            puntos = [dict(zip(('at', 'lat', 'lon', 'acc'), f)) for f in db.execute('SELECT * FROM puntos ORDER BY at')]
            anterior = leer(carpeta, 'pregunta.json', {})
            conocidos = lugares + mios.get('ignorados', [])
            if anterior and ahora - anterior['at'] < 7 * 86400:
                conocidos = conocidos + [anterior]  # Callar también es una respuesta, por una semana.
            sitio = repetido(visitas(puntos), conocidos)
            if sitio and avisar(clave, pregunta(sitio)):
                escribir(carpeta, 'pregunta.json', {'at': ahora, 'lat': sitio[-1]['centro']['lat'], 'lon': sitio[-1]['centro']['lon']})
        return 'nuevo' if nuevo else 'igual'


def main():
    ahora = datetime.datetime.now().timestamp()
    if sys.argv[1] == 'probe':
        p = valida(recoger(), ahora)
        print(f"última ubicación: hace {(ahora - p['at']) / 60:.0f} min, margen {p['acc']:.0f} m")
        return
    assert sys.argv[1] == 'run'
    import fcntl
    os.umask(0o077)
    sys.path.insert(0, '/opt/karen-tools/avisos')
    import cumpleanos
    with open(CARPETA / 'cerrojo', 'w') as cerrojo:
        try:
            fcntl.flock(cerrojo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        try:
            pasada(CARPETA, ahora, recoger, cumpleanos.enviar)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            print('sin ubicación esta vez:', type(error).__name__)  # Reintenta sola en dos minutos.


if __name__ == '__main__':
    main()
