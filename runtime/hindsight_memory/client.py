"""Small opt-in LAN client. No SDK, paid API, fallback or automatic ingestion."""
import argparse
import json
from pathlib import Path
import ssl
import urllib.request

from .guard import BANKS, retain_item, checked_text


class MemoryClient:
    def __init__(self, token_file, ca_file):
        self.key = Path(token_file).read_text().strip()
        if len(self.key) < 32:
            raise ValueError('Missing dedicated memory credential')
        self.context = ssl.create_default_context(cafile=str(ca_file))

    def request(self, bank, action, body):
        if bank not in BANKS or action not in {'retain', 'recall', 'reflect'}:
            raise ValueError('Unregistered memory scope')
        if action == 'retain':
            retain_item(body, bank)
        else:
            checked_text(body.get('query'), 800)
        request = urllib.request.Request('https://192.168.100.115:19443/memory/' + bank + '/' + action,
            data=json.dumps(body).encode(), headers={'Content-Type': 'application/json',
                                                    'Authorization': 'Bearer ' + self.key})
        with urllib.request.urlopen(request, context=self.context, timeout=300) as response:
            return json.loads(response.read(1024 * 1024))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--token-file', type=Path, required=True)
    parser.add_argument('--ca-file', type=Path, required=True)
    parser.add_argument('--bank', choices=sorted(BANKS), required=True)
    commands = parser.add_subparsers(dest='command', required=True)
    for action in ['recall', 'reflect']:
        commands.add_parser(action).add_argument('query')
    load = commands.add_parser('import')
    load.add_argument('records', type=Path)
    load.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if args.command == 'import':
        if args.records.stat().st_size > 128000:
            parser.error('Review batches must stay below 128000 bytes')
        records = [json.loads(line) for line in args.records.read_text(encoding='utf-8').splitlines() if line.strip()]
        if not 1 <= len(records) <= 10:
            parser.error('Use review batches of 1–10 records')
        # Validate the entire batch before sending the first record.
        documents = [retain_item(record, args.bank)[0]['document_id'] for record in records]
        if not args.apply:
            print(json.dumps({'preview': True, 'records': len(records), 'documents': documents}))
            return
        client = MemoryClient(args.token_file, args.ca_file)
        for record in records:
            print(json.dumps(client.request(args.bank, 'retain', record)))
    else:
        client = MemoryClient(args.token_file, args.ca_file)
        print(json.dumps(client.request(args.bank, args.command, {'query': args.query}), ensure_ascii=False))


if __name__ == '__main__':
    main()
