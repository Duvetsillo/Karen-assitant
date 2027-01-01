"""Chat with a live view of the model's own activity. This computer only."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
import time
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import MODELS, Engine, gpu, model_path  # noqa: E402
from link import ServerTurn  # noqa: E402

WEB = Path(__file__).resolve().parent / 'web'
ASSETS = {'/': ('index.html', 'text/html'), '/style.css': ('style.css', 'text/css'),
          **{f'/{name}.js': (f'{name}.js', 'text/javascript') for name in ('app', 'brain', 'shape', 'frames', 'markdown')}}
REAL = 'karen-servidor'
IDLE_SECONDS = 45      # give the GPU back to Karen
MAX_BODY = 256 * 1024


def valid_chat(body):
    if not isinstance(body, dict) or body.get('model') not in (REAL, *MODELS) or type(body.get('thinking', False)) is not bool:
        raise ValueError('Petición no válida')
    messages = body.get('messages')
    if not isinstance(messages, list) or not 1 <= len(messages) <= 200 or len(messages) % 2 == 0:
        raise ValueError('Conversación no válida')
    for index, message in enumerate(messages):
        if (not isinstance(message, dict) or message.get('role') != ('assistant' if index % 2 else 'user')
                or not isinstance(message.get('content'), str) or not message['content'].strip()):
            raise ValueError('Conversación no válida')
    return body['model'], [{key: m[key] for key in ('role', 'content')} for m in messages], body.get('thinking', False)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, engine):
        self.engine, self.turn = engine, ServerTurn(engine)
        super().__init__(('127.0.0.1', port), Handler)

    def release_when_idle(self):
        while True:
            time.sleep(5)
            engine = self.engine
            if engine.name and time.monotonic() - engine.used_at > IDLE_SECONDS and engine.lock.acquire(blocking=False):
                try:
                    engine.unload()
                finally:
                    engine.lock.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def allowed(self):
        host = self.headers.get('Host', '')
        origin = self.headers.get('Origin')
        return (urlsplit('//' + host).hostname in ('127.0.0.1', 'localhost')
                and (not origin or urlsplit(origin).netloc == host)
                and self.headers.get('Sec-Fetch-Site', 'none') in ('none', 'same-origin'))

    def head(self, status, kind, length=None):
        self.send_response(status)
        for name, value in (('Content-Type', kind + '; charset=utf-8'), ('Cache-Control', 'no-store'),
                            ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'no-referrer'),
                            ('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; object-src 'none'; "
                                                        "base-uri 'none'; frame-ancestors 'none'")):
            self.send_header(name, value)
        if length is not None:
            self.send_header('Content-Length', str(length))
        self.end_headers()

    def reply(self, status, value):
        data = json.dumps(value, ensure_ascii=False).encode()
        self.head(status, 'application/json', len(data))
        self.wfile.write(data)

    def do_GET(self):
        if not self.allowed():
            return self.reply(403, {'error': 'Solo disponible en este equipo'})
        if self.path == '/api/state':
            engine, memory = self.server.engine, gpu()
            return self.reply(200, {
                'loaded': engine.name, 'busy': engine.lock.locked(),
                'gpu': memory and dict(zip(('free_mib', 'total_mib', 'busy_percent'), memory)),
                'models': [{'id': REAL, 'label': 'Karen del servidor', 'note': 'La de WhatsApp, con su memoria y herramientas',
                            'optional_thinking': False, 'server': True, **units(MODELS['karen-4b']), 'available': available(MODELS['karen-4b'])}] + [
                           {'id': key, 'label': spec['label'], 'note': spec['note'],
                            'optional_thinking': spec['optional_thinking'], **units(spec), 'available': available(spec)}
                           for key, spec in MODELS.items()]})
        if self.path not in ASSETS:
            return self.reply(404, {'error': 'No existe'})
        name, kind = ASSETS[self.path]
        data = (WEB / name).read_bytes()
        self.head(200, kind, len(data))
        self.wfile.write(data)

    def do_POST(self):
        if not self.allowed() or self.headers.get('Content-Type') != 'application/json':
            return self.reply(403, {'error': 'Solo disponible en este equipo'})
        if self.path == '/api/stop':
            self.server.engine.cancel.set()
            self.server.turn.stop()
            return self.reply(200, {'ok': True})
        if self.path != '/api/chat':
            return self.reply(404, {'error': 'No existe'})
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= MAX_BODY:
                raise ValueError('Conversación demasiado larga')
            model, messages, thinking = valid_chat(json.loads(self.rfile.read(length)))
        except (ValueError, RecursionError) as error:
            return self.reply(400, {'error': 'Petición no válida' if isinstance(error, json.JSONDecodeError) else str(error)})
        engine = self.server.engine
        if not engine.lock.acquire(timeout=2):
            return self.reply(409, {'error': 'Todavía estoy con otra respuesta'})
        try:
            self.head(200, 'application/x-ndjson')
            events = (self.server.turn.chat(messages[-1]['content']) if model == REAL
                      else engine.chat(model, messages, thinking))
            try:
                for event in events:
                    self.send(event)
            except (RuntimeError, ValueError, KeyError, StopIteration) as error:
                self.send({'t': 'error', 'error': str(error) or 'Error del motor'})
            finally:
                events.close()
        except OSError:
            pass    # The page was closed: events.close() already stopped the model.
        finally:
            engine.lock.release()

    def send(self, event):
        self.wfile.write(json.dumps(event, ensure_ascii=False).encode() + b'\n')
        self.wfile.flush()


def units(spec):
    """To draw the brain at rest; the loaded model always has the last word."""
    return dict(zip(('layers', 'per_layer'), spec['size']))


def available(spec):
    try:
        return model_path(spec).is_file()
    except (OSError, ValueError, StopIteration, KeyError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8790)
    server = Server(parser.parse_args().port, Engine())
    threading.Thread(target=server.release_when_idle, daemon=True).start()
    print(f'Karen · chat neuronal en http://127.0.0.1:{server.server_port}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.engine.cancel.set()
        with server.engine.lock:
            server.engine.unload()


if __name__ == '__main__':
    main()
