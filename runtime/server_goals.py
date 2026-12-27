"""Pregunta al dueño los domingos por WhatsApp como va con sus metas.

Uso: metas.py dry [AAAA-MM-DD] | probe | send
La pregunta la escribe este programa, no el modelo. La respuesta la apunta el complemento karen-goals.
"""
import datetime, fcntl, json, os, sys
from pathlib import Path
from zoneinfo import ZoneInfo

CARPETA = Path('/var/lib/karen/avisos')
ZONA = ZoneInfo('America/Santo_Domingo')
TOQUES = ['«{m}» lleva {n} semanas esperándote. No muerde: media hora esta semana y lo cuentas.',
          '{n} semanas sin tocar «{m}». ¿Sigue siendo una meta o ya es decoración?',
          '«{m}» y tú llevan {n} semanas sin hablarse. Alguien tiene que dar el primer paso, y ella no puede.']


def parada(meta, avance):
    """Semanas contestadas seguidas, contando desde la ultima, sin avance en la meta."""
    n = 0
    for semana in sorted(avance, reverse=True):
        if avance[semana].get(str(meta['n'])):
            break
        n += 1
    return n


def pregunta(metas, preguntadas, avance, hoy):
    lineas = ['🎯 Domingo de metas. ¿Qué avanzaste esta semana?', '', *(f"{m['n']}. {m['nombre']}" for m in metas), '',
              'Contesta con el número y lo que hiciste, uno por línea: «1 entregué la tarea». Si no hubo nada, dime «nada».']
    quietas = sorted(((parada(m, avance), m) for m in metas), key=lambda x: (-x[0], x[1]['n']))
    if quietas and quietas[0][0] >= 3:
        n, m = quietas[0]
        lineas += ['', '👀 ' + TOQUES[hoy.toordinal() // 7 % len(TOQUES)].format(m=m['nombre'], n=n)]
    antes = [s for s in preguntadas if s < str(hoy)]
    if antes and max(antes) not in avance:
        lineas += ['', 'Y el domingo pasado me dejaste en visto. Yo no olvido. 😌']
    return '\n'.join(lineas)


def leer(nombre, falta=None):
    archivo = CARPETA / nombre
    return falta if falta is not None and not archivo.exists() else json.loads(archivo.read_text(encoding='utf-8'))


def repartir(metas, ahora, preguntadas, avance, guardar, envio):
    """Pregunta una vez cada domingo, de 18:00 a 21:59. Devuelve True si fallo y hay que reintentar."""
    hoy = ahora.date()
    if hoy.weekday() != 6 or not 18 <= ahora.hour < 22 or str(hoy) in preguntadas:
        return False
    if not envio(pregunta(metas, preguntadas, avance, hoy)):
        return True
    guardar({**preguntadas, str(hoy): ahora.isoformat(timespec='seconds')})
    return False


def main():
    modo, ahora = sys.argv[1], datetime.datetime.now(ZONA)
    metas, preguntadas, avance = leer('metas.json')['metas'], leer('metas-pregunta.json', {}), leer('metas-avance.json', {})
    if modo == 'dry':
        print(pregunta(metas, preguntadas, avance, datetime.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else ahora.date()))
        return
    import cumpleanos
    if modo == 'probe':
        ok = cumpleanos.enviar('🔧 Prueba de Karen: así te preguntaré los domingos a las 6 p. m. No hace falta que contestes ahora.\n\n' +
                               pregunta(metas, {}, {}, ahora.date()))
        print('enviado' if ok else 'fallo')
        raise SystemExit(not ok)
    assert modo == 'send'
    with open(CARPETA / 'metas-cerrojo', 'w') as cerrojo:
        fcntl.flock(cerrojo, fcntl.LOCK_EX | fcntl.LOCK_NB)

        def guardar(datos):
            temporal = CARPETA / 'metas-pregunta.tmp'
            temporal.write_text(json.dumps(datos, indent=1), encoding='utf-8')
            os.replace(temporal, CARPETA / 'metas-pregunta.json')
        raise SystemExit(repartir(metas, ahora, leer('metas-pregunta.json', {}), avance, guardar, cumpleanos.enviar))


if __name__ == '__main__':
    main()
