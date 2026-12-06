"""Trusted, versioned founder catalog. There is no runtime registry mutation API."""
import json
from pathlib import Path

FOUNDERS = frozenset({'karen', 'aqua', 'rebecca'})


def load_registry():
    data = json.loads(Path(__file__).with_name('registry.json').read_text(encoding='utf-8'))
    agents = data.get('agents', [])
    if data.get('schema') != 1 or len(agents) != 3 or {a['id'] for a in agents} != FOUNDERS:
        raise ValueError('Invalid founder registry')
    rooms = {r['id'] for r in data['rooms']}
    for agent in agents:
        if agent['room'] not in rooms or agent['tools'] or agent['permissions'] or agent['autonomy']['enabled']:
            raise ValueError('Unreviewed authority in registry')
    return data
