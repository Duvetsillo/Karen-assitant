"""Administrative identity copies. Never interpret agent messages as configuration."""
import json
from pathlib import Path

from mindspace.registry import FOUNDERS


def load_residents(path):
    path = Path(path)
    if path.stat().st_size > 16384:
        raise ValueError('Excessive resident configuration')
    data = json.loads(path.read_text(encoding='utf-8'))
    if set(data) != {'schema', 'agents'} or data['schema'] != 1:
        raise ValueError('Invalid resident configuration')
    agents = data['agents']
    if not isinstance(agents, dict) or not agents or not set(agents) <= FOUNDERS:
        raise ValueError('Unknown resident')
    result = {}
    for agent, names in agents.items():
        if not isinstance(names, list) or not 1 <= len(names) <= 4:
            raise ValueError('Missing identity')
        paths = [Path(name) for name in names if isinstance(name, str)]
        if len(paths) != len(names) or any(not p.is_absolute() or p.is_symlink() or
                                         not p.is_file() or p.stat().st_size > 96000 for p in paths):
            raise ValueError('Invalid identity path')
        values = [p.read_text(encoding='utf-8') for p in paths]
        if any(not s.strip() for s in values) or sum(map(len, values)) > 24000:
            raise ValueError('Empty or excessive identity')
        result[agent] = paths
    return result
