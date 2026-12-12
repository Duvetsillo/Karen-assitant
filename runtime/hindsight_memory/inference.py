"""Scoped native Ollama endpoint in the existing shared admission process."""
import hmac
import json
import os
from pathlib import Path
import threading
import urllib.request


def validate(payload):
    if not isinstance(payload, dict) or payload.get('model') != 'qwen3.5:4b':
        raise ValueError('Only the evaluated CPU model is allowed')
    messages = payload.get('messages')
    if not isinstance(messages, list) or not 1 <= len(messages) <= 32:
        raise ValueError('Invalid messages')
    for message in messages:
        if (not isinstance(message, dict) or set(message) - {'role', 'content'} or
                message.get('role') not in {'system', 'user', 'assistant'} or
                not isinstance(message.get('content'), str)):
            raise ValueError('Text-only memory inference')
    if sum(len(m['content']) for m in messages) > 42000:
        raise ValueError('Memory context exceeds budget')
    schema = payload.get('format')
    if schema is not None and not isinstance(schema, dict) and schema != 'json':
        raise ValueError('Invalid output schema')
    requested = payload.get('options', {}).get('num_predict', 1536)
    if type(requested) is not int or not 1 <= requested <= 3072:
        raise ValueError('Memory output exceeds budget')
    result = {'model': 'qwen3.5:4b', 'messages': messages, 'stream': False,
              'think': False, 'options': {'num_ctx': 16384, 'num_predict': requested,
                                        'num_gpu': 0, 'temperature': 0}}
    if schema is not None:
        result['format'] = schema
    return result


def handle_memory(handler):
    expected = os.environ.get('KAREN_HINDSIGHT_INFERENCE_TOKEN', '')
    if not expected or not hmac.compare_digest(handler.headers.get('Authorization', ''), 'Bearer ' + expected):
        handler.respond(401, {'error': 'unauthorized'})
        return
    try:
        length = int(handler.headers.get('Content-Length', '0'))
        if not 0 < length <= 128000 or handler.headers.get('Transfer-Encoding'):
            raise ValueError('Invalid body size')
        payload = validate(json.loads(handler.rfile.read(length)))
    except (ValueError, TypeError, AttributeError, RecursionError):
        handler.respond(400, {'error': 'invalid_memory_request'})
        return
    try:
        # Lower priority than user conversations. No parallel CPU inference.
        with handler.server.admission.lease(priority=4, timeout=30, cancel=threading.Event()):
            if not handler.server.manager.permitted('qwen3.5:4b'):
                raise OSError('Model unavailable')
            available = next(int(line.split()[1]) * 1024 for line in
                             Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'))
            payload['keep_alive'] = handler.server.manager.keep_alive('qwen3.5:4b', available)
            request = urllib.request.Request('http://127.0.0.1:11434/api/chat',
                data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(request, timeout=240) as response:
                data = response.read(512000)
            result = json.loads(data)
            if not result.get('done') or not isinstance(result.get('message', {}).get('content'), str):
                raise ValueError('Incomplete inference')
            handler.respond(200, result)
    except TimeoutError:
        handler.respond(429, {'error': 'memory_admission_busy'})
    except (OSError, ValueError, StopIteration):
        handler.respond(503, {'error': 'memory_inference_unavailable'})
