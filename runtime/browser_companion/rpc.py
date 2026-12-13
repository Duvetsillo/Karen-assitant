"""Small bounded client for the existing Guardian Unix frame protocol."""
import json
import socket


class Client:
    def __init__(self, path):
        self.path = str(path)

    def request(self, operation, **fields):
        payload = json.dumps({'operation': operation, **fields}).encode() + b'\n'
        if len(payload) > 70000:
            raise ValueError('Authority budget exceeded')
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(5)
            connection.connect(self.path)
            connection.sendall(payload)
            with connection.makefile('rb') as stream:
                raw = stream.readline(70001)
        if len(raw) > 70000 or not raw.endswith(b'\n'):
            raise PermissionError('Incomplete independent authorization')
        value = json.loads(raw)
        if value.get('ok') is not True:
            raise PermissionError('Independent Guardian blocked operation')
        return value['result']
