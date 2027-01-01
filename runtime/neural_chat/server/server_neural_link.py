"""Offer one owner turn to the neural chat. None means: use Ollama as always."""
import json
import os
import socket
import time

SOCKET = '/var/lib/karen/neuronal/turno.sock'
TURN_SECONDS = 200
MAX_REPLY = 1024 * 1024


def answer(value, asked, cancelled, path=SOCKET):
    if (not asked or not os.path.exists(path) or value.get('think')
            or any(message.get('images') for message in value.get('messages', []))):
        return None
    try:
        with socket.socket(socket.AF_UNIX) as link:
            link.settimeout(1)
            link.connect(path)
            link.sendall(json.dumps({'asked': asked}).encode() + b'\n')
            if json.loads(_line(link, time.monotonic() + 1, cancelled)).get('take') is not True:
                return None
            link.settimeout(5)
            link.sendall(json.dumps(value).encode() + b'\n')
            link.settimeout(1)
            reply = json.loads(_line(link, time.monotonic() + TURN_SECONDS, cancelled))['reply']
        message = reply['message']
        if (reply['done'] is not True or message['role'] != 'assistant' or not isinstance(message['content'], str)
                or not (message['content'].strip() or message.get('tool_calls'))):
            return None
        return reply
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _line(link, deadline, cancelled):
    data = b''
    while not data.endswith(b'\n'):
        if cancelled.is_set() or time.monotonic() > deadline or len(data) > MAX_REPLY:
            raise OSError('neural link ended')
        try:
            part = link.recv(65536)
        except TimeoutError:
            continue
        if not part:
            raise OSError('neural link closed')
        data += part
    return data


def frames(reply, stream):
    if not stream:
        return [reply]
    return [{'model': reply.get('model'), 'message': reply['message'], 'done': False},
            {**reply, 'message': {'role': 'assistant', 'content': ''}}]
