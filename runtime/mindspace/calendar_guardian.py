"""Create-only iCloud broker. Reuses root-peer, exact, expiring approval authority."""
import argparse
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import socketserver

from .note_guardian import Handler, NoteGuardian
from .storage import canonical


def validate_event(content):
    event = json.loads(content)
    if not isinstance(event, dict) or set(event) != {'calendar', 'title', 'start', 'end'}:
        raise ValueError('Exact event fields required')
    for key, limit in [('calendar', 200), ('title', 300), ('start', 64), ('end', 64)]:
        value = event[key]
        if not isinstance(value, str) or not value.strip() or len(value) > limit or any(ord(c) < 32 for c in value):
            raise ValueError('Invalid event field')
    start, end = datetime.fromisoformat(event['start']), datetime.fromisoformat(event['end'])
    if (start.utcoffset() is None or end.utcoffset() is None or
            not timedelta(0) < end - start <= timedelta(days=1)):
        raise ValueError('Explicit timezone and duration up to one day required')
    return event


class CalendarGuardian(NoteGuardian):
    action = 'calendar.create'
    destination = 'iCloud; exact calendar in approved content'

    def __init__(self, state, agent_uid, writer=None):
        super().__init__(state, state, agent_uid)
        self.writer = writer or self.create

    def propose(self, request):
        content = canonical(validate_event(request['content']))
        return super().propose({**request, 'content': content})

    def execute(self, event_id, content):
        return self.writer(validate_event(content))

    @staticmethod
    def create(event):
        import icloud_calendar
        directory = Path(os.environ['CREDENTIALS_DIRECTORY'])
        credentials_path = directory / 'icloud.json'
        if credentials_path.stat().st_mode & 0o037:
            raise PermissionError('Unsafe credentials')
        credentials = json.loads(credentials_path.read_text())
        return icloud_calendar.create_event(event['calendar'], event['title'],
            datetime.fromisoformat(event['start']), datetime.fromisoformat(event['end']),
            credentials=credentials)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--socket', type=Path, required=True)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--agent-uid', type=int, required=True)
    args = parser.parse_args()
    guardian = CalendarGuardian(args.state, args.agent_uid)
    # Handler obtains peer UID from SO_PEERCRED; no caller-supplied identity.
    with socketserver.UnixStreamServer(str(args.socket), Handler) as server:
        server.guardian = guardian
        os.chmod(args.socket, 0o660)
        try:
            server.serve_forever()
        finally:
            guardian.close()


if __name__ == '__main__':
    main()
