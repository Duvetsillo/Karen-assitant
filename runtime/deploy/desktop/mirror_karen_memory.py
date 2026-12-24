"""Copy Karen's own server notes into the Obsidian vault on this PC.

The server is only read. Nothing is deleted from the vault, notes edited by the
user are never overwritten, and replaced versions are kept outside the vault.
"""
import argparse
import base64
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from server_knowledge import SENSITIVE_TEXT

HOST = 'karen-local'
INDEX = '00 - Copia semanal.md'
NAME = re.compile(r'(?:MEMORY|memory/[\w][\w .-]{0,120})\.md')
REMOTE = r'''
import base64, json, pathlib
root = pathlib.Path('/var/lib/karen/workspace')
notes = {}
for path in [root / 'MEMORY.md', *sorted((root / 'memory').glob('*.md'))]:
    if path.is_file() and not path.is_symlink() and path.stat().st_size <= 512 * 1024:
        notes[path.relative_to(root).as_posix()] = base64.b64encode(path.read_bytes()).decode()
print(json.dumps(notes))
'''


def fetch():
    done = subprocess.run(
        ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', HOST,
         'pct', 'exec', '101', '--', 'python3', '-B', '-'],
        input=REMOTE.encode(), capture_output=True, timeout=90,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if done.returncode:
        raise OSError('server_unavailable')
    return {name: base64.b64decode(data) for name, data in json.loads(done.stdout).items()}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name('.' + path.name + '.tmp')
    temporary.write_bytes(data)
    os.replace(temporary, path)


def mirror(notes, target, state, now):
    """Bring new and changed notes to target; return the names by outcome."""
    target, state = Path(target), Path(state)
    manifest_file = state / 'manifest.json'
    manifest = json.loads(manifest_file.read_text(encoding='utf-8')) if manifest_file.exists() else {}
    result = {'new': [], 'updated': [], 'kept_user_edit': [], 'skipped': [], 'unchanged': 0}

    def place(name, data):
        path = target / name
        current = path.read_bytes() if path.exists() else None
        if current is not None and digest(current) == digest(data):
            manifest[name] = digest(data)
            return 'unchanged'
        if current is not None:
            if digest(current) != manifest.get(name):
                return 'edited'
            write(state / 'versiones' / f'{now:%Y-%m-%d_%H%M%S}' / name, current)
        write(path, data)
        manifest[name] = digest(data)
        return 'updated' if current is not None else 'new'

    for name, data in sorted(notes.items()):
        if not NAME.fullmatch(name):
            result['skipped'].append(name)
            continue
        if not data.strip():
            continue  # OpenClaw creates empty daily files.
        try:
            sensitive = SENSITIVE_TEXT.search(data.decode('utf-8-sig'))
        except UnicodeError:
            sensitive = True
        if sensitive:
            result['skipped'].append(name)
            continue
        if digest(data) == manifest.get(name) and (target / name).exists():
            result['unchanged'] += 1
            continue
        outcome = place(name, data)
        if outcome == 'edited':
            # The user's text stays; the server version goes beside it.
            result['kept_user_edit'].append(name)
            place(name[:-3] + ' (servidor).md', data)
        elif outcome == 'unchanged':
            result['unchanged'] += 1
        else:
            result[outcome].append(name)
    write(manifest_file, json.dumps(manifest, indent=2, ensure_ascii=False).encode())
    return result


def index_note(result, target, now):
    names = sorted(path.relative_to(target).as_posix()[:-3] for path in Path(target).rglob('*.md')
                   if path.name != INDEX)
    folder = Path(target).name

    def listed(key):
        return ', '.join(result[key]) or 'ninguna'
    return ('---\ntags: [karen, memoria, respaldo]\nupdated: "' + now.isoformat(timespec='seconds') + '"\n---\n\n'
            '# Copia semanal de las notas de Karen\n\n'
            'Cada domingo, la PC copia aquí las notas que Karen escribe en su servidor. '
            'La copia no borra notas ni sobrescribe las que edites.\n\n'
            f'- Última copia: {now:%Y-%m-%d %H:%M}\n'
            f'- Nuevas: {listed("new")}\n- Actualizadas: {listed("updated")}\n'
            f'- Editadas por ti, sin sobrescribir: {listed("kept_user_edit")}\n'
            f'- Omitidas por posibles credenciales o formato: {listed("skipped")}\n\n'
            '## Notas\n\n' + ''.join(f'- [[{folder}/{name}]]\n' for name in names)).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vault', type=Path, required=True)
    parser.add_argument('--folder', default='Karen Asistant/Memoria del servidor')
    parser.add_argument('--state', type=Path, required=True)
    args = parser.parse_args()
    now = datetime.now()
    args.state.mkdir(parents=True, exist_ok=True)
    try:
        if not (args.vault / '.obsidian').is_dir():
            raise OSError('vault_not_found')
        target = args.vault / args.folder
        result = mirror(fetch(), target, args.state, now)
        write(target / INDEX, index_note(result, target, now))
        code = 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        result, code = {'error': type(error).__name__ + ': ' + str(error)[:200]}, 1
    line = json.dumps({'at': now.isoformat(timespec='seconds'), **result}, ensure_ascii=False)
    with (args.state / 'historial.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(line + '\n')
    if sys.stdout:
        print(line)
    raise SystemExit(code)


if __name__ == '__main__':
    main()
