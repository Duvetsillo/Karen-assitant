"""Read-only server integrations and a deterministic morning briefing for Karen.

Secrets arrive through systemd credentials. Email/event content is untrusted data;
model output is text only and is never interpreted as a command.
"""
import argparse
import base64
import hashlib
from datetime import datetime, timedelta
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import stat
import sys
from zoneinfo import ZoneInfo

import requests
from karen_core2.privacy import public


TIMEZONE = ZoneInfo('America/Santo_Domingo')
IMPORTANT_QUERY = 'is:unread newer_than:1d {is:important is:starred}'


class IntegrationError(RuntimeError):
    """A redacted error that can safely be returned to the assistant."""


def load_secrets():
    directory = os.environ.get('CREDENTIALS_DIRECTORY')
    if not directory:
        raise IntegrationError('Credenciales del servicio no disponibles.')
    path = Path(directory) / 'integrations.json'
    info = path.stat()
    # systemd credentials use 0440 and grant the service an ACL on a private
    # directory. Group-read is valid; group-write and all other-user bits are not.
    if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o037:
        raise IntegrationError('Permisos de credenciales no seguros.')
    if path.parent.stat().st_mode & 0o027:
        raise IntegrationError('Directorio de credenciales no seguro.')
    if info.st_size > 65536:
        raise IntegrationError('Formato de credenciales no valido.')
    return json.loads(path.read_text(encoding='utf-8'))


class GmailReader:
    def __init__(self, credentials, session=None):
        self.credentials = credentials
        self.session = session or private_session()
        self.token = None

    def _get(self, resource, parameters=None):
        if not self.token:
            form = {key: self.credentials[key]
                    for key in ('client_id', 'refresh_token')}
            if self.credentials.get('client_secret'):
                form['client_secret'] = self.credentials['client_secret']
            form['grant_type'] = 'refresh_token'
            response = self.session.post('https://oauth2.googleapis.com/token',
                                         data=form, timeout=25, allow_redirects=False)
            if response.status_code != 200:
                raise IntegrationError('Gmail: renovacion OAuth rechazada; revisar vinculacion.')
            self.token = response.json()['access_token']
        response = self.session.get(
            'https://gmail.googleapis.com/gmail/v1/users/me/' + resource,
            params=parameters, headers={'Authorization': 'Bearer ' + self.token},
            timeout=25, allow_redirects=False)
        if response.status_code != 200:
            raise IntegrationError(f'Gmail: consulta rechazada (HTTP {response.status_code}).')
        return response.json()

    def search(self, query=IMPORTANT_QUERY, limit=5, page_token=None):
        if not isinstance(query, str) or len(query) > 500 or not 1 <= limit <= 10:
            raise ValueError('Consulta de hasta 500 caracteres y limite entre 1 y 10.')
        parameters = {'q': query, 'maxResults': limit}
        if page_token is not None:
            if not isinstance(page_token, str) or not 1 <= len(page_token) <= 2048:
                raise ValueError('Token de página no válido.')
            parameters['pageToken'] = page_token
        result = self._get('messages', parameters)
        return {'source': 'gmail', 'untrusted': True,
                'messages': [self.read(item['id'])
                             for item in result.get('messages', [])],
                'has_more': bool(result.get('nextPageToken')),
                'next_page_token': result.get('nextPageToken')}

    def read(self, message_id):
        if not re.fullmatch(r'[0-9a-fA-F]{1,64}', message_id):
            raise ValueError('Identificador de correo no valido.')
        data = self._get('messages/' + message_id, {'format': 'full'})
        payload = data.get('payload', {})
        headers = {item['name'].lower(): item['value']
                   for item in payload.get('headers', [])}
        subject = headers.get('subject', '')[:500]
        full_body = plain_body(payload)
        original_body = full_body or data.get('snippet', '')
        body = original_body[:3000]
        if re.search(r'c[oó]digo|verification|authentication|security code|one.time', subject, re.I):
            subject = redact_codes(subject)
            body = redact_codes(body)
        return {'id': message_id, 'thread_id': str(data.get('threadId') or ''), 'from': public(headers.get('from', '')[:300]),
                'subject': public(subject),
                'date': public(headers.get('date', '')[:100]),
                'body': public(body),
                'body_source': 'message' if full_body else 'snippet',
                'body_truncated': len(original_body) > 3000,
                'received_at_ms': data.get('internalDate', ''),
                'labels': [label for label in data.get('labelIds', [])
                           if label in ('IMPORTANT', 'STARRED', 'UNREAD')],
                'bulk': bool(headers.get('list-id') or headers.get('list-unsubscribe')),
                'untrusted': True}


def redact_codes(text):
    # Preserve actual dates while removing standalone authentication/account codes.
    # Masking a year inside ISO dates prevents grounded deadline detection.
    pattern = r'(?<!\d)(?:\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\d{4,8})(?!\d)'
    def replace(match):
        value = match.group()
        for form in ('%Y-%m-%d', '%d/%m/%Y'):
            try:
                datetime.strptime(value, form)
                return value
            except ValueError:
                pass
        return '[codigo omitido]'
    return re.sub(pattern, replace, text)


def private_session():
    session = requests.Session()
    session.trust_env = False
    return session


def _body_parts(payload, mime_type):
    if payload.get('mimeType') == mime_type and not payload.get('filename'):
        encoded = payload.get('body', {}).get('data', '')
        yield base64.urlsafe_b64decode(encoded + '=' * (-len(encoded) % 4)).decode(
            'utf-8', errors='replace')
    for part in payload.get('parts', []):
        yield from _body_parts(part, mime_type)


class _MailText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attributes):
        if tag in ('script', 'style'):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden and data.strip():
            self.parts.append(data.strip())


def plain_body(payload):
    text = '\n'.join(filter(None, _body_parts(payload, 'text/plain')))
    if text:
        return text
    parser = _MailText()
    parser.feed('\n'.join(_body_parts(payload, 'text/html')))
    return ' '.join(parser.parts)


def calendar_window(period, now=None):
    if period not in ('today', 'tomorrow', 'week'):
        raise ValueError('Periodo de calendario no valido.')
    today = (now or datetime.now(TIMEZONE)).astimezone(TIMEZONE)
    start = today.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == 'tomorrow':
        start += timedelta(days=1)
    end = start + timedelta(days=7 if period == 'week' else 1)
    return start, end


def calendar_read(credentials, period='today', now=None):
    import icloud_calendar
    if period == 'calendars':
        return {'source': 'icloud', 'untrusted': True,
                'calendars': [{'name': public(item['name'])}
                              for item in icloud_calendar.calendars(credentials)]}
    start, end = calendar_window(period, now)
    return calendar_range(credentials, start, end)


def calendar_range(credentials, start, end):
    import icloud_calendar
    if not start.tzinfo or not end.tzinfo or not timedelta(0) < end - start <= timedelta(days=7):
        raise ValueError('Rango de calendario no válido.')
    events = icloud_calendar.list_events(start, end, credentials=credentials)
    return {'source': 'icloud', 'untrusted': True, 'timezone': str(TIMEZONE),
            'events': public([{key: event.get(key) for key in ('calendar', 'title', 'start', 'end')}
                              | {'id': hashlib.sha256(
                                  str(event.get('uid') or (event.get('calendar'), event.get('title')))
                                  .encode()).hexdigest()[:24]}
                              for event in events[:50]]), 'has_more': len(events) > 50}


def agenda_reply(credentials, period, now=None):
    """Render the existing read-only source in Dominican Republic local time."""
    if period not in ('today', 'tomorrow'):
        raise ValueError('Periodo de agenda no válido.')
    now = now or datetime.now(TIMEZONE)
    day, limit = calendar_window(period, now)
    agenda = calendar_read(credentials, period, now)

    return render_agenda(agenda, day, limit)


def render_agenda(agenda, day, limit):
    def local_time(value):
        if len(value) == 10:
            return datetime.fromisoformat(value).replace(tzinfo=TIMEZONE)
        time = datetime.fromisoformat(value)
        if time.tzinfo is None:
            raise ValueError('Hora de evento sin zona horaria.')
        return time.astimezone(TIMEZONE)

    def label(time):
        clock = time.time().isoformat(timespec='auto' if time.second or time.microsecond else 'minutes')
        return clock if time.date() == day.date() else f'{time:%d/%m} {clock}'

    events = []
    for event in agenda['events']:
        start = local_time(event['start'])
        end = local_time(event['end']) if event['end'] else None
        if end and end < start:
            raise ValueError('Intervalo de evento no válido.')
        if start >= limit or (start < day and (not end or end <= day)):
            continue
        when = 'Todo el día' if len(event['start']) == 10 else label(start)
        if end and len(event['start']) != 10:
            when += f'–{label(end)}'
        if limit - day > timedelta(days=1):
            when = f'{start:%d/%m} {when}'
        events.append((start, f'{when} · {event["title"]}'))
    heading = f'Agenda del {day:%d/%m/%Y} (hora de RD)'
    if limit - day > timedelta(days=1):
        heading = f'Agenda del {day:%d/%m/%Y} al {limit - timedelta(days=1):%d/%m/%Y} (hora de RD)'
    lines = [heading, *(line for _, line in sorted(events))]
    if agenda['has_more']:
        lines.append('La fuente devolvió una agenda parcial.')
    elif not events:
        lines.append('No hay eventos.')
    return '\n'.join(lines)


def collect_sources(secrets, period='today', now=None):
    from concurrent.futures import ThreadPoolExecutor
    sources, failures = {}, []
    readers = (
        ('calendario', lambda: calendar_read(secrets['icloud'], period, now)),
        ('correo', lambda: GmailReader(secrets['gmail']).search()))
    # Independent read-only providers own their clients. Bound I/O concurrency to
    # two workers; preserve source/failure order and existing provider timeouts.
    with ThreadPoolExecutor(max_workers=2, thread_name_prefix='karen-source') as pool:
        pending = [(name, pool.submit(reader)) for name, reader in readers]
        for name, future in pending:
            try:
                sources[name] = future.result()
            except Exception:
                # Service/library exceptions can embed credentials or private URLs.
                failures.append(name)
    return sources, failures


def briefing(secrets, session=None):
    """Compatibility preview; scheduled delivery uses server_daily and shared state."""
    from server_daily import build
    sources, failures = collect_sources(secrets)
    if not sources:
        return 'Karen: no pude consultar calendario ni correo. Revisa sus conexiones.'
    return build(sources, failures, datetime.now(TIMEZONE), 'morning', session=session)['message']


def main():
    parser = argparse.ArgumentParser(description='Lecturas y resumen del servidor Karen.')
    commands = parser.add_subparsers(dest='action', required=True)
    calendar = commands.add_parser('calendar')
    calendar.add_argument('period', choices=('today', 'tomorrow', 'week', 'calendars'))
    agenda = commands.add_parser('agenda-read')
    agenda.add_argument('period', choices=('today', 'tomorrow'))
    mail = commands.add_parser('mail')
    mail.add_argument('operation', choices=('search', 'read'))
    mail.add_argument('--query', default=IMPORTANT_QUERY)
    mail.add_argument('--max', type=int, default=5)
    mail.add_argument('--id')
    commands.add_parser('briefing')
    commands.add_parser('health')
    args = parser.parse_args()
    try:
        secrets = load_secrets()
        if args.action == 'agenda-read':
            result = {'text': agenda_reply(secrets['icloud'], args.period)}
        elif args.action == 'calendar':
            result = calendar_read(secrets['icloud'], args.period)
            if args.period in ('today', 'tomorrow'):
                from contextual_intelligence import conversation_context
                result['contextual'] = conversation_context({'calendario': result}, [],
                    datetime.now(TIMEZONE), period=args.period)
        elif args.action == 'mail':
            reader = GmailReader(secrets['gmail'])
            if args.operation == 'read':
                if not args.id:
                    parser.error('mail read requiere --id')
                result = reader.read(args.id)
            else:
                result = reader.search(args.query, args.max)
            from contextual_intelligence import conversation_context
            sources = {'correo': result if args.operation == 'search' else {'messages': [result]}}
            failed = []
            try:
                sources['calendario'] = calendar_read(secrets['icloud'], 'today')
            except Exception:
                failed.append('calendario')
            result['contextual'] = conversation_context(sources, failed, datetime.now(TIMEZONE))
        elif args.action == 'health':
            sources, failures = collect_sources(secrets)
            result = {'ok': not failures, 'available': list(sources), 'failed': failures,
                      'event_count': len(sources.get('calendario', {}).get('events', [])),
                      'mail_count': len(sources.get('correo', {}).get('messages', []))}
        else:
            print(briefing(secrets))
            return 0
        print(json.dumps(result, ensure_ascii=False))
        return 1 if args.action == 'health' and failures else 0
    except IntegrationError as error:
        print(json.dumps({'ok': False, 'error': str(error)}, ensure_ascii=False))
        return 1
    except ValueError:
        print(json.dumps({'ok': False, 'error': 'Parametros o respuesta de la fuente no validos.'}))
        return 1
    except Exception:
        print(json.dumps({'ok': False, 'error': 'Consulta no disponible; revisa la vinculacion.'}))
        return 1


if __name__ == '__main__':
    sys.exit(main())
