"""Fixed read/sync commands for the server environment; no shell or action execution."""
import argparse
import asyncio
import json
import os
import signal
from pathlib import Path
import sys

from server_environment import EnvironmentStore, infrastructure, mirror_home


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['infra', 'home-search', 'home-watch', 'events'])
    parser.add_argument('--query', default='')
    parser.add_argument('--after', type=int, default=0)
    args = parser.parse_args()
    try:
        config = json.loads(Path(os.environ.get('KAREN_INFRASTRUCTURE_CONFIG',
                                               '/etc/karen-infrastructure.json')).read_text())
        if args.operation == 'infra':
            print(json.dumps({'untrusted': True, 'nodes': infrastructure(config.get('nodes', {}))}))
            return 0
        # Additive tables share the existing server SQLite. Never create it by typo.
        path = Path(os.environ.get('KAREN_ENVIRONMENT_DB',
                                  '/var/lib/karen/.openclaw/state/openclaw.sqlite'))
        if not path.is_file():
            raise ValueError('Existing state database required')
        store = EnvironmentStore(path)
        try:
            if args.operation == 'home-search':
                print(json.dumps({'untrusted': True, 'candidates': store.search(args.query)}, ensure_ascii=False))
            elif args.operation == 'events':
                print(json.dumps({'events': store.events(args.after), 'replay_complete': False}))
            else:
                home = config['home_assistant']
                token = os.environ.get(home['token_env'])
                if not token:
                    raise ValueError('Home Assistant credential missing')
                import threading
                stop = threading.Event()
                signal.signal(signal.SIGTERM, lambda *_: stop.set())
                signal.signal(signal.SIGINT, lambda *_: stop.set())
                asyncio.run(mirror_home(home, token, store, stop))
        finally:
            store.close()
        return 0
    except (OSError, ValueError, KeyError, ImportError, RuntimeError):
        print(json.dumps({'ok': False, 'error': 'environment_not_configured'}))
        return 1


if __name__ == '__main__':
    sys.exit(main())
