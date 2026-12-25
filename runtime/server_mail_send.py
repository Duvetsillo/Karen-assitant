"""Envia un correo ya aprobado. Unico programa con permiso de envio; no puede leer el buzon.

Escucha en un socket local. Nunca reintenta: un envio dudoso se comunica como dudoso.
KAREN_MAIL_ONLY_SELF=1 limita el destino a la propia cuenta.
"""
import base64, datetime, json, os, re, socketserver, sys, urllib.error, urllib.parse, urllib.request
from email.message import EmailMessage
from pathlib import Path

ADDRESS = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63})+")
FIELDS = {'op', 'id', 'to', 'subject', 'body', 'thread_id', 'in_reply_to'}
DAILY = 20


def post(url, data, headers):
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=30) as r:
        return json.loads(r.read(100000))


def build(request):
    if set(request) - FIELDS or not all(isinstance(v, str) for v in request.values()):
        raise ValueError('Campos no validos')
    if not re.fullmatch(r'[0-9a-f-]{36}', request.get('id', '')) or not ADDRESS.fullmatch(request.get('to', '')):
        raise ValueError('Destino no valido')
    subject, body = request.get('subject', ''), request.get('body', '')
    if not subject.strip() or len(subject) > 200 or not body.strip() or len(body) > 5000 or re.search(r'[\r\n]', subject):
        raise ValueError('Asunto o texto no valido')
    message = EmailMessage()
    message['To'], message['Subject'] = request['to'], subject
    parent = request.get('in_reply_to', '')
    if parent:
        if not re.fullmatch(r'<[^<>\s]{3,900}>', parent):
            raise ValueError('Referencia no valida')
        message['In-Reply-To'] = message['References'] = parent
    message.set_content(body)
    result = {'raw': base64.urlsafe_b64encode(message.as_bytes()).decode()}
    if request.get('thread_id'):
        if not re.fullmatch(r'[0-9a-f]{8,32}', request['thread_id']):
            raise ValueError('Hilo no valido')
        result['threadId'] = request['thread_id']
    return result


class Sender:
    def __init__(self, state, secret, only_self, post=post, today=datetime.date.today):
        self.log, self.secret, self.only_self, self.post, self.today = Path(state) / 'envios.json', secret, only_self, post, today

    def record(self, log, identity, status):
        log[identity] = {'dia': str(self.today()), 'estado': status}
        temporary = self.log.with_suffix('.tmp')
        temporary.write_text(json.dumps(dict(list(log.items())[-500:])), encoding='utf-8')
        os.replace(temporary, self.log)

    def handle(self, request):
        secret = self.secret()
        if request.get('op') == 'status':
            return {'ready': bool(secret), 'only_self': self.only_self}
        if request.get('op') != 'send':
            raise ValueError('Operacion no valida')
        message = build(request)
        if not secret:
            return {'status': 'no_permission'}
        if self.only_self and request['to'].lower() != secret['account'].lower():
            return {'status': 'test_mode'}
        log = json.loads(self.log.read_text(encoding='utf-8')) if self.log.exists() else {}
        if request['id'] in log:
            return {'status': 'duplicate'}
        if sum(row['dia'] == str(self.today()) for row in log.values()) >= DAILY:
            return {'status': 'daily_limit'}
        form = {key: secret[key] for key in ('client_id', 'client_secret', 'refresh_token') if secret.get(key)}
        try:
            token = self.post('https://oauth2.googleapis.com/token',
                              urllib.parse.urlencode({**form, 'grant_type': 'refresh_token'}).encode(), {})['access_token']
        except Exception:
            return {'status': 'no_permission'}
        self.record(log, request['id'], 'dudoso')  # Before sending, so that a crash cannot lead to a second copy.
        try:
            sent = self.post('https://gmail.googleapis.com/gmail/v1/users/me/messages/send', json.dumps(message).encode(),
                             {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
            if not sent.get('id'):
                return {'status': 'uncertain'}
        except urllib.error.HTTPError as error:
            if 400 <= error.code < 500:
                self.record(log, request['id'], 'rechazado')
                return {'status': 'rejected'}
            return {'status': 'uncertain'}
        except Exception:
            return {'status': 'uncertain'}
        self.record(log, request['id'], 'enviado')
        return {'status': 'sent'}


def credential():
    path = Path(os.environ.get('CREDENTIALS_DIRECTORY', '/nonexistent')) / 'mail-send.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None


def main():
    os.umask(0o117)  # The socket is for this user and the assistant's group only.
    sender = Sender(os.environ['STATE_DIRECTORY'], credential, os.environ.get('KAREN_MAIL_ONLY_SELF', '1') != '0')

    class Handler(socketserver.StreamRequestHandler):
        timeout = 10

        def handle(self):
            try:
                answer = sender.handle(json.loads(self.rfile.readline(60000)))
            except Exception as error:
                print('rechazada:', type(error).__name__, file=sys.stderr, flush=True)
                answer = {'status': 'invalid'}
            self.wfile.write(json.dumps(answer).encode() + b'\n')
    with socketserver.UnixStreamServer(os.environ['RUNTIME_DIRECTORY'] + '/mail.sock', Handler) as server:
        server.serve_forever()


if __name__ == '__main__':
    main()
