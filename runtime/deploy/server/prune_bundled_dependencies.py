"""Use audited root dependencies instead of stale copies bundled by Baileys.

Run after installing the pinned deployment. This changes only the two known
bundled package directories and updates lock metadata to match the real tree.
Never run this against a user profile or an unvalidated deployment path.
"""
import argparse
import json
from pathlib import Path
import shutil


PINNED = {'ws': '8.23.1', 'music-metadata': '11.16.0'}
BUNDLED = Path('node_modules/@openclaw/whatsapp/node_modules/baileys/node_modules')


def prune(root):
    root = Path(root).resolve(strict=True)
    if not (root / 'package-lock.json').is_file():
        raise ValueError('Deployment lockfile required.')
    targets = []
    for name, version in PINNED.items():
        fallback = root / 'node_modules' / name / 'package.json'
        package = json.loads(fallback.read_text(encoding='utf-8'))
        if package.get('name') != name or package.get('version') != version:
            raise ValueError('Audited fallback dependency does not match the pinned version.')
        target = root / BUNDLED / name
        if target.is_symlink():
            raise ValueError('Refusing a symlinked bundled package.')
        if target.exists():
            target.resolve(strict=True).relative_to(root)
            bundled = json.loads((target / 'package.json').read_text(encoding='utf-8'))
            if bundled.get('name') != name:
                raise ValueError('Unexpected bundled package.')
            targets.append(target)
    # Validate every target before removing any package.
    for target in targets:
        shutil.rmtree(target)
    for lock in (root / 'package-lock.json', root / 'node_modules/.package-lock.json'):
        if not lock.is_file():
            continue
        data = json.loads(lock.read_text(encoding='utf-8'))
        for name in PINNED:
            data.get('packages', {}).pop((BUNDLED / name).as_posix(), None)
        temporary = lock.with_suffix('.security-tmp')
        temporary.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
        temporary.replace(lock)
    return [target.name for target in targets]


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('deployment')
    print(json.dumps({'removed_stale_bundles': prune(parser.parse_args().deployment)}))
