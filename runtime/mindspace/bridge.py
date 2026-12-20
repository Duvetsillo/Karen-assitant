"""Restricted adapter to the existing inference admission service, never its gateway token."""
import http.client
import json
from pathlib import Path
import queue
import socket
import threading
import time

from .resident_inference import OutputLimitError


class UnavailableBridge:
    def stream(self, history, text, cancel):
        raise ConnectionError('Agent integration unavailable')
        yield  # Keep the protocol a generator; no synthetic replies.


class ProxyTextBridge:
    """Text-only projection of trusted founder identities, not full operational parity.

    Production Guardian alone receives the proxy credential. Existing Karen remains
    unchanged. This adapter has no tool executor, gateway credential or vault access.
    """
    def __init__(self, token, identity_paths, *, port=11435, seconds=120, output_tokens=256, resident=None):
        if (not isinstance(token, str) or len(token) < 32 or type(port) is not int or not 1 <= port <= 65535 or
                type(seconds) is not int or not 1 <= seconds <= 120 or
                type(output_tokens) is not int or not 1 <= output_tokens <= 256):
            raise ValueError('Invalid trusted bridge configuration')
        identities = [Path(path).read_text(encoding='utf-8') for path in identity_paths]
        if not identities or any(not value.strip() for value in identities) or sum(map(len, identities)) > 24000:
            raise ValueError('Missing or excessive original identity')
        self.identity = '\n\n'.join(identities)
        if resident is not None and resident not in {'karen', 'aqua', 'rebecca'}:
            raise ValueError('Unknown resident')
        self.resident = resident
        self.token, self.port, self.seconds, self.output_tokens = token, port, seconds, output_tokens
        self.transport_slot = threading.BoundedSemaphore(1)

    def stream(self, history, text, cancel):
        if not self.transport_slot.acquire(blocking=False):
            raise ConnectionError('Previous transport still draining')
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=self.seconds)
        finished = threading.Event()
        deadline = time.monotonic() + self.seconds
        incoming = queue.Queue(maxsize=8)
        transport = {'socket': None}

        def abort_wire():
            # HTTP/1.0 and Connection: close detach the socket from the
            # connection while response.fp still owns its read handle.
            current = transport['socket'] or connection.sock
            if current:
                try:
                    current.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

        def put(kind, value=None):
            while not finished.is_set() and not cancel.is_set():
                try:
                    incoming.put((kind, value), timeout=.05)
                    return
                except queue.Full:
                    pass

        def read_transport():
            response = None
            try:
                if cancel.is_set() or finished.is_set():
                    return
                messages = [{'role': 'system', 'content': self.identity + '\nCanal de texto limitado de Mindspace. '
                             'No tienes herramientas en este canal. No afirmes haber realizado acciones externas.'}]
                messages += history + [{'role': 'user', 'content': text}]
                payload = {
                    'model': 'qwen3.5:9b', 'messages': messages, 'stream': True, 'think': False,
                    'options': {'num_predict': self.output_tokens, 'num_ctx': 8192, 'num_thread': 4}}
                if self.resident:
                    payload = {'agent': self.resident, 'history': history, 'text': text}
                connection.request('POST', '/mindspace/chat' if self.resident else '/api/chat', json.dumps(payload),
                    {'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json',
                     'X-Karen-Priority': '0'})
                # Retain an independent handle: on Windows HTTPConnection.close()
                # invalidates its socket object even while response.fp can still read.
                transport['socket'] = connection.sock.dup()
                response = connection.getresponse()
                if response.status != 200:
                    raise ConnectionError('Inference unavailable')
                while not finished.is_set() and not cancel.is_set():
                    line = response.readline(65537)
                    if not line:
                        break
                    if len(line) > 65536:
                        raise ValueError('Excessive inference frame')
                    put('line', line)
                put('eof')
            except (OSError, ValueError):
                put('error')
            finally:
                # A blocking reader owns its file handle. A cancelled caller
                # never waits for response.close() to acquire that reader's lock.
                if response is not None:
                    response.close()
                connection.close()
                if transport['socket'] is not None:
                    transport['socket'].close()
                self.transport_slot.release()

        reader = threading.Thread(target=read_transport, daemon=True)
        reader.start()
        started, first, characters, complete = time.monotonic(), None, 0, False
        try:
            while True:
                if cancel.is_set() or time.monotonic() >= deadline:
                    cancel.set()
                    raise InterruptedError('Cancelled')
                try:
                    kind, line = incoming.get(timeout=.05)
                except queue.Empty:
                    continue
                if kind == 'error':
                    raise ConnectionError('Inference unavailable')
                if kind == 'eof':
                    break
                frame = json.loads(line)
                message = frame.get('message', {})
                if frame.get('error') == 'output_limit':
                    raise OutputLimitError()
                if frame.get('error') or message.get('tool_calls'):
                    raise PermissionError('Non-text inference output blocked')
                chunk = message.get('content', '')
                if not isinstance(chunk, str):
                    raise ValueError('Invalid inference output')
                characters += len(chunk)
                if characters > 16000:
                    raise ValueError('Response budget exceeded')
                if chunk:
                    first = first if first is not None else time.monotonic() - started
                    yield {'type': 'text', 'text': chunk}
                if frame.get('done') is True:
                    complete = True
                    duration = frame.get('eval_duration')
                    tokens = frame.get('eval_count')
                    yield {'type': 'done', 'metrics': {
                        'first_token_seconds': first, 'total_seconds': time.monotonic() - started,
                        'tokens': tokens if type(tokens) is int else None,
                        'prompt_tokens': frame.get('prompt_eval_count') if type(frame.get('prompt_eval_count')) is int else None,
                        'tokens_per_second': tokens / (duration / 1e9)
                        if type(tokens) is int and type(duration) in (int, float) and duration > 0 else None}}
                    break
            if not complete:
                raise ConnectionError('Incomplete inference stream')
        finally:
            finished.set()
            abort_wire()
            # At most one draining reader per adapter. Its socket timeout remains
            # bounded; a new transport cannot start until it releases the slot.
            reader.join(.2)
