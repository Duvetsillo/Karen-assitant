"""Resuelve a quien va un correo consultando el buzon real. Solo lectura.

Entrada JSON: para (nombre o direccion), dicho (lo que escribio el dueño), responder.
El modelo no elige direcciones: o las escribio el dueño, o salen de un correo real.
"""
from email.utils import getaddresses
import json
import re
import sys
import unicodedata

ADDRESS = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63})+")
AUTOMATIC = re.compile(r'no-?_?reply|notification|mailer-daemon|newsletter|donotreply', re.I)
SELF = {'yo', 'mi', 'mi mismo', 'dayver', 'mi correo', 'mi direccion', 'mi propio correo', 'mi propia direccion', 'mi email', 'mi gmail'}


def plain(text):
    text = unicodedata.normalize('NFKD', str(text)).encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.findall(r'[a-z0-9]+', text))


class Mailbox:
    def __init__(self, get):
        self.get = get

    def headers(self, query, limit):
        for item in self.get('messages', {'q': query, 'maxResults': limit}).get('messages', []):
            data = self.get('messages/' + item['id'], {'format': 'metadata', 'metadataHeaders': ['From', 'To', 'Subject', 'Message-ID']})
            yield data, {h['name'].lower(): h['value'] for h in data.get('payload', {}).get('headers', [])}

    def people(self, name, own):
        found, words = {}, plain(name).split()
        for query, field in ((f'from:({" ".join(words)})', 'from'), (f'in:sent to:({" ".join(words)})', 'to')):
            for _, headers in self.headers(query, 15):
                for shown, address in getaddresses([headers.get(field, '')]):
                    known = plain(shown + ' ' + address.split('@')[0]).split()
                    if (ADDRESS.fullmatch(address) and address.lower() != own and not AUTOMATIC.search(address)
                            and all(any(k.startswith(w) for k in known) for w in words)):
                        found.setdefault(address.lower(), shown[:80] or address)
        return found

    def resolve(self, para, dicho='', responder=False):
        own = self.get('profile')['emailAddress'].lower()
        address = ADDRESS.search(para or '')
        if address:
            address = address.group().lower()
            if address not in {a.lower() for a in ADDRESS.findall(dicho)}:
                return {'error': 'Esa dirección no la escribió Dayver. Pídele la dirección exacta o el nombre.'}
            name = ''
        elif plain(para) in SELF:
            address, name = own, 'tú'
        elif len(plain(para)) < 3:
            return {'error': 'Falta saber a quién. Pregúntaselo a Dayver.'}
        else:
            people = self.people(para, own)
            if not people:
                return {'error': f'No encuentro a «{para}» en el correo de Dayver. Pídele la dirección.'}
            if len(people) > 1:
                return {'candidatos': [f'{n} <{a}>' for a, n in list(people.items())[:5]]}
            (address, name), = people.items()
        result = {'to': address, 'name': name,
                  'written_before': address == own or bool(self.get('messages', {'q': f'in:sent to:{address}', 'maxResults': 1}).get('messages'))}
        if responder:
            last = next(self.headers(f'from:{address}', 1), None)
            if not last:
                return {'error': 'No hay ningún correo de esa persona al que responder.'}
            data, headers = last
            result.update(thread_id=str(data.get('threadId') or ''), in_reply_to=headers.get('message-id', ''),
                          subject=' '.join(headers.get('subject', '').split())[:180])
        return result


def main():
    sys.path.insert(0, '/opt/karen-tools')
    import server_assistant
    try:
        request = json.loads(sys.stdin.read(20000))
        reader = server_assistant.GmailReader(server_assistant.load_secrets()['gmail'])
        print(json.dumps(Mailbox(reader._get).resolve(request['para'], request.get('dicho', ''), request.get('responder') is True)))
    except Exception as error:
        print(type(error).__name__, file=sys.stderr)
        print(json.dumps({'error': 'No pude consultar el correo ahora mismo.'}))


if __name__ == '__main__':
    main()
