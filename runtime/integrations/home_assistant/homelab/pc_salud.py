"""Cuenta la salud de esta PC a Home Assistant cada 20 s, solo dentro de la red de casa. No abre puertos.

Solo envía cifras: procesador, memoria, gráfica, discos y tiempo encendida. Para quitarlo:
borra la tarea programada «Karen PC Salud».
"""
import ctypes, json, pathlib, shutil, string, subprocess, time, urllib.request
OCULTO = subprocess.CREATE_NO_WINDOW
k = ctypes.windll.kernel32
k.GetTickCount64.restype = ctypes.c_uint64


class Memoria(ctypes.Structure):
    _fields_ = [('largo', ctypes.c_uint32), ('carga', ctypes.c_uint32)] + [(n, ctypes.c_uint64) for n in ('total', 'libre', 'a', 'b', 'c', 'd', 'e')]


def tiempos():
    t = [ctypes.c_uint64() for _ in range(3)]
    k.GetSystemTimes(*[ctypes.byref(x) for x in t])
    return [x.value for x in t]


def grafica():
    try:
        s = subprocess.run(['nvidia-smi', '--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total', '--format=csv,noheader,nounits'],
                           capture_output=True, text=True, timeout=8, creationflags=OCULTO).stdout.strip().split(', ')
        return {'nombre': s[0].replace('NVIDIA GeForce ', ''), 'temp': round(float(s[1])), 'uso': round(float(s[2])), 'memoria': round(100 * float(s[3]) / float(s[4]))}
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def discos():
    r = []
    for letra in string.ascii_uppercase:
        if k.GetDriveTypeW(f'{letra}:\\') == 3:
            try:
                u = shutil.disk_usage(f'{letra}:\\')
                r.append({'nombre': f'Disco {letra}', 'uso': round(100 * u.used / u.total), 'libre_gb': round(u.free / 1024**3)})
            except OSError:
                pass
    return r


def lectura(antes):
    ahora = tiempos()
    ocio, nucleo, usuario = [b - a for a, b in zip(antes, ahora)]
    m = Memoria(largo=ctypes.sizeof(Memoria))
    k.GlobalMemoryStatusEx(ctypes.byref(m))
    return ahora, {'at': int(time.time()), 'cpu': round(100 * (1 - ocio / max(1, nucleo + usuario))), 'memoria': m.carga,
                   'grafica': grafica(), 'discos': discos(), 'horas': round(k.GetTickCount64() / 3.6e6, 1)}


def main():
    k.CreateMutexW.restype = ctypes.c_void_p
    guarda = k.CreateMutexW(None, False, 'Local\\KarenPCSalud')  # una sola copia
    if k.GetLastError() == 183:
        return guarda
    url = json.loads(pathlib.Path(__file__).with_suffix('.json').read_text(encoding='utf-8'))['url']
    antes, espera = tiempos(), 2
    while True:
        time.sleep(espera)
        try:
            antes, dato = lectura(antes)
            urllib.request.urlopen(urllib.request.Request(url, json.dumps(dato).encode(), {'Content-Type': 'application/json'}), timeout=8).read()
            espera = 20
        except OSError:  # sin red o Home Assistant reiniciando
            espera = min(120, espera * 2)


if __name__ == '__main__':
    main()
