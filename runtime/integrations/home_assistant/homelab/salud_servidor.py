"""Salud de un servidor Proxmox, solo lectura. Con --avisar la envía a Home Assistant junto con la de Karen."""
import glob, json, os, subprocess, sys, time, urllib.request
SERVICIOS = {'karen-assistant': 'Conversación', 'karen-inference': 'Pensamiento', 'karen-neural': 'Actividad', 'karen-mail-send': 'Correo',
             'karen-calendar-guardian': 'Agenda', 'karen-note-guardian': 'Notas', 'karen-browser-read': 'Lectura web',
             'karen-resident-relay': 'Enlace', 'karen-casa': 'Panel de casa', 'ollama': 'Modelos locales'}


def corre(*a, t=15):
    return subprocess.run(a, capture_output=True, text=True, timeout=t).stdout


def temperatura():
    for d in glob.glob('/sys/class/hwmon/hwmon*'):
        if open(d + '/name').read().strip() in ('k10temp', 'coretemp', 'zenpower'):
            return round(int(open(d + '/temp1_input').read()) / 1000)


def discos():
    r = []
    for d in json.loads(corre('lsblk', '-dJo', 'NAME,MODEL,TYPE'))['blockdevices']:
        if d['type'] != 'disk' or d['name'].startswith(('zram', 'zd', 'loop')):
            continue
        # smartctl usa su código de salida como máscara: distinto de cero no es un fallo. Un disco dormido no se despierta.
        x = json.loads(corre('smartctl', '-n', 'standby', '-jHA', '/dev/' + d['name']) or '{}')
        r.append({'nombre': (d['model'] or d['name']).strip(), 'temp': x.get('temperature', {}).get('current'), 'bien': x.get('smart_status', {}).get('passed')})
    return r


def uso():
    def cpu():
        v = [int(x) for x in open('/proc/stat').readline().split()[1:9]]
        return sum(v), v[3] + v[4]
    a = cpu(); time.sleep(1); b = cpu()
    m = {l.split(':')[0]: int(l.split()[1]) for l in open('/proc/meminfo')}
    s = os.statvfs('/')
    return {'cpu': round(100 * (1 - (b[1] - a[1]) / max(1, b[0] - a[0]))), 'memory': round(100 * (1 - m['MemAvailable'] / m['MemTotal'])),
            'memory_total_gb': round(m['MemTotal'] / 1048576), 'root': round(100 * (1 - s.f_bavail / s.f_blocks)),
            'uptime_hours': round(float(open('/proc/uptime').read().split()[0]) / 3600, 1)}


def karen():
    a, b = corre('pct', 'exec', '101', '--', 'bash', '-c', 'systemctl is-active ' + ' '.join(SERVICIOS)
                 + '; echo ---; cat /var/lib/karen/owner-compute-mode/compute-mode.json').split('---')
    return {'servicios': [{'nombre': n, 'activo': e == 'active'} for n, e in zip(SERVICIOS.values(), a.split())], 'modo': json.loads(b).get('mode')}


def junta(**partes):
    r = {'at': int(time.time())}
    for k, f in partes.items():
        try:
            r[k] = f()
        except Exception as e:
            r[k] = None
            print(k, type(e).__name__, file=sys.stderr)
    return r


if __name__ == '__main__':
    if '--avisar' in sys.argv:
        r = junta(temp=temperatura, discos=discos, uso=uso, karen=karen)
        url = json.load(open('/etc/karen-salud.json'))['url']
        urllib.request.urlopen(urllib.request.Request(url, json.dumps(r).encode(), {'Content-Type': 'application/json'}), timeout=10).read()
    else:
        print(json.dumps(junta(temp=temperatura, discos=discos), ensure_ascii=False))
