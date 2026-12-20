"""LAN read-only Neural Core. One shared sampler; no inference or control API."""
import ipaddress
from collections import deque
import json
import os
from pathlib import Path
import re
from http.client import HTTPConnection, HTTPException
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import urllib.request

ROOT = Path(__file__).resolve().parent / 'neural_web'
COMMAND_CENTER = ROOT.parent / 'command_center'
COMMAND_ASSETS = {
    '/command-center/': ('index.html', 'text/html; charset=utf-8'),
    '/command-center/app.js': ('app.js', 'text/javascript; charset=utf-8'),
    '/command-center/style.css': ('style.css', 'text/css; charset=utf-8'),
}


class Resources:
    def __init__(self, proc=Path('/proc'), cgroup=Path('/sys/fs/cgroup')):
        self.proc, self.cgroup, self.previous = proc, cgroup, None

    def sample(self):
        result = {'cpu_percent': None, 'ram_used_bytes': None, 'ram_total_bytes': None,
                  'cpu_scope': 'host', 'ram_scope': 'host'}
        try:
            values = [int(v) for v in (self.proc / 'stat').read_text().splitlines()[0].split()[1:9]]
            total, idle = sum(values), values[3] + values[4]
            if self.previous and total > self.previous[0]:
                result['cpu_percent'] = round(100 * (1 - (idle - self.previous[1]) / (total - self.previous[0])), 1)
            self.previous = total, idle
            memory = dict(line.split(':', 1) for line in (self.proc / 'meminfo').read_text().splitlines())
            result['ram_total_bytes'] = int(memory['MemTotal'].split()[0]) * 1024
            result['ram_used_bytes'] = result['ram_total_bytes'] - int(memory['MemAvailable'].split()[0]) * 1024
            # LXC resource view when the container has a finite memory budget.
            maximum = (self.cgroup / 'memory.max').read_text().strip()
            if maximum != 'max':
                result.update(ram_scope='container', ram_total_bytes=int(maximum),
                              ram_used_bytes=int((self.cgroup / 'memory.current').read_text()))
        except (OSError, ValueError, KeyError, IndexError):
            pass
        return result


class Sampler:
    def __init__(self, token, url='http://127.0.0.1:11435', *, execution_observer=None, compute_observer=None):
        self.token, self.url = token, url
        self.execution_observer = execution_observer
        self.compute_observer = compute_observer
        self.compute_sample = None
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.resources = Resources()
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.cursor, self.epoch, self.version = 0, None, 0
        self.history = deque(maxlen=128)
        self.slow_at = 0
        self.value = {'schema': 1, 'backend': 'disconnected', 'events': [], 'active': [], 'last': None}
        self.slow = {'ollama': 'unknown', 'gateway': 'unknown', 'servers': 'disconnected',
                     'home_assistant': 'disconnected', 'memory_events': 'unavailable',
                     'tool_events': 'results_only', 'resident_models': []}

    def read(self, path):
        request = urllib.request.Request(self.url + path, headers={'Authorization': 'Bearer ' + self.token})
        with self.opener.open(request, timeout=1.5) as response:
            body = response.read(128 * 1024 + 1)
            if len(body) > 128 * 1024:
                raise ValueError('Telemetry too large')
            return json.loads(body)

    def read_execution(self):
        port, credential = self.execution_observer
        connection = HTTPConnection('127.0.0.1', port, timeout=1)
        try:
            connection.request('GET', '/api/execution/telemetry', headers={'Authorization': 'Bearer ' + credential})
            with connection.getresponse() as response:
                if response.status != 200:
                    raise ValueError('Execution observer unavailable')
                content = response.read(4097)
                if len(content) > 4096:
                    raise ValueError('Execution telemetry too large')
                value = json.loads(content)
        finally:
            connection.close()
        if not isinstance(value, dict) or value.get('schema') != 1:
            raise ValueError('Unsupported execution contract')
        count_keys = ('projects', 'pending', 'completed')
        if any(type(value.get(key)) is not int or value[key] < 0 for key in count_keys):
            raise ValueError('Invalid execution counts')
        active, node = value.get('active'), value.get('node')
        if (not isinstance(active, list) or any(agent not in ('karen', 'aqua', 'rebecca') for agent in active) or
                (node is not None and (not isinstance(node, str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,39}', node)))):
            raise ValueError('Invalid execution attribution')
        # This stream is LAN read-only. Drop extra fields even if upstream adds them.
        devices = value.get('devices')
        device_keys = ('observed', 'offline', 'stale', 'unverified')
        public_counts = {key: devices[key] for key in device_keys} if isinstance(devices, dict) and all(
            type(devices.get(key)) is int and 0 <= devices[key] <= 200 for key in device_keys) else None
        return {'schema': 1, **{key: value[key] for key in count_keys}, 'node': node, 'devices': public_counts,
                'revoked': value.get('revoked') is True, 'guardian': value.get('guardian') is True,
                'active': sorted(set(active)) if node and value.get('guardian') is True and not value.get('revoked') else []}

    def poll(self):
        now = time.monotonic()
        if now >= self.slow_at:
            self.slow_at = now + 5
            self.slow.update(self.resources.sample())
            try:
                data = self.read('/api/ps')
                self.slow.update(ollama='connected', resident_models=[
                    m['name'] for m in data.get('models', []) if m.get('name') in {'qwen3.5:4b', 'qwen3.5:9b'}])
            except (OSError, ValueError, KeyError):
                self.slow.update(ollama='disconnected', resident_models=[])
            try:
                with socket.create_connection(('127.0.0.1', 18789), timeout=.3):
                    self.slow['gateway'] = 'reachable'
            except OSError:
                self.slow['gateway'] = 'disconnected'
            if self.execution_observer is not None:
                try:
                    self.slow['execution'] = self.read_execution()
                except (OSError, ValueError, TypeError, HTTPException):
                    self.slow['execution'] = None
            if self.compute_observer is not None:
                from desktop_compute_status import poll_compute_status

                self.compute_sample = poll_compute_status(*self.compute_observer)
        try:
            value = self.read('/neural/snapshot?after=' + str(self.cursor))
            if value.get('schema') != 1:
                raise ValueError('Unsupported event contract')
            if self.epoch != value['epoch']:
                self.cursor = 0
                self.history.clear()
                value['reset_required'] = True
            self.history.extend(value['events'])
            value['events'] = list(self.history)
            self.epoch, self.cursor = value['epoch'], value['cursor']
            value['backend'] = 'connected'
        except (OSError, ValueError, KeyError):
            value = {'schema': 1, 'backend': 'disconnected', 'events': [], 'active': [], 'last': None}
        telemetry = dict(self.slow)
        if self.compute_observer is not None:
            sample = self.compute_sample
            telemetry['windows'] = {key: entry for key, entry in sample.items() if key != 'offer'} \
                if sample and sample['offer'].current() else None
        value.update(telemetry=telemetry, sampled_at=time.time())
        with self.lock:
            self.version += 1
            self.value = value

    def snapshot(self):
        with self.lock:
            return self.version, dict(self.value)

    def run(self):
        while not self.stop.is_set():
            self.poll()
            self.stop.wait(.5)


class NeuralServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, sampler):
        self.sampler = sampler
        self.slots = threading.BoundedSemaphore(16)
        self.hosts = {'localhost', '127.0.0.1', address[0]}
        super().__init__(address, Handler)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def headers_for(self, status, kind, length=None):
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        if length is not None:
            self.send_header('Content-Length', str(length))
        self.end_headers()

    def do_GET(self):
        try:
            peer = ipaddress.ip_address(self.client_address[0])
            host = urlsplit('http://' + self.headers.get('Host', '')).hostname
            origin = self.headers.get('Origin')
            local_hosts = self.server.hosts | {self.connection.getsockname()[0]}
            if not (peer.is_private or peer.is_loopback) or host not in local_hosts:
                self.send_error(403)
                return
            if self.headers.get('Sec-Fetch-Site') == 'cross-site' or (origin and urlsplit(origin).netloc != self.headers.get('Host')):
                self.send_error(403)
                return
            if self.path == '/events':
                self.headers_for(200, 'text/event-stream')
                self.wfile.write(b'retry: 2000\n\n')
                previous = -1
                cursor, epoch = 0, None
                while not self.server.sampler.stop.is_set():
                    version, value = self.server.sampler.snapshot()
                    if version != previous:
                        # Initial connection is a snapshot, not replayed visual activity.
                        if previous == -1:
                            value['events'] = []
                        else:
                            if epoch != value.get('epoch'):
                                cursor = 0
                            value['events'] = [event for event in value['events'] if event['id'] > cursor]
                        cursor, epoch = value.get('cursor', 0), value.get('epoch')
                        packet = json.dumps(value, separators=(',', ':'), allow_nan=False)
                        self.wfile.write(('event: snapshot\ndata: ' + packet + '\n\n').encode())
                        self.wfile.flush()
                        previous = version
                    self.server.sampler.stop.wait(.25)
                return
            if self.path == '/health':
                _, value = self.server.sampler.snapshot()
                data = json.dumps({'ready': True, 'backend': value['backend']}).encode()
                kind = 'application/json'
            elif self.path in COMMAND_ASSETS:
                name, kind = COMMAND_ASSETS[self.path]
                asset = COMMAND_CENTER / name
                if not asset.is_file():
                    self.send_error(404)
                    return
                data = asset.read_bytes()
            else:
                paths = {'/': ('index.html', 'text/html; charset=utf-8'),
                         '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
                         '/style.css': ('style.css', 'text/css; charset=utf-8')}
                if self.path not in paths:
                    self.send_error(404)
                    return
                name, kind = paths[self.path]
                data = (ROOT / name).read_bytes()
            self.headers_for(200, kind, len(data))
            self.wfile.write(data)
        except (OSError, ValueError):
            self.close_connection = True


def main():
    address = os.environ.get('KAREN_NEURAL_BIND', '127.0.0.1')
    ipaddress.ip_address(address)
    observer = None
    credential_file = os.getenv('KAREN_EXECUTION_OBSERVER_FILE')
    if credential_file:
        port = int(os.getenv('KAREN_EXECUTION_OBSERVER_PORT', '8780'))
        credential = Path(credential_file).read_text().strip()
        if not 1 <= port <= 65535 or not credential.isascii() or not 32 <= len(credential) <= 256:
            raise ValueError('Invalid execution observer configuration')
        observer = (port, credential)
    compute_observer = None
    windows_file = os.getenv('KAREN_WINDOWS_OBSERVER_FILE')
    if windows_file:
        port = int(os.getenv('KAREN_WINDOWS_OBSERVER_PORT', '11437'))
        token = Path(windows_file).read_text().strip()
        if not 1 <= port <= 65535 or not 32 <= len(token) <= 256 or any(not 33 <= ord(c) <= 126 for c in token):
            raise ValueError('Invalid Windows observer configuration')
        compute_observer = (port, token)
    sampler = Sampler(os.environ['KAREN_INFERENCE_TOKEN'], execution_observer=observer, compute_observer=compute_observer)
    server = NeuralServer((address, int(os.environ.get('KAREN_NEURAL_PORT', '8766'))), sampler)
    thread = threading.Thread(target=sampler.run, daemon=True, name='neural-sampler')
    thread.start()
    try:
        server.serve_forever(poll_interval=.25)
    finally:
        sampler.stop.set()
        server.server_close()
        thread.join(5)


if __name__ == '__main__':
    main()
