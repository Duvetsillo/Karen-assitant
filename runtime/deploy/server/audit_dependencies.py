"""Read-only checks for the two active server dependency installations.

Print only check names and vulnerability counts, never npm output or local paths.
No packages are installed, repaired, or pruned by this command.
"""
import argparse
import json
from pathlib import Path
import subprocess


BUNDLED = Path('node_modules/@openclaw/whatsapp/node_modules/baileys/node_modules')


def check_installation(root, package, version, policy, runner=subprocess.run):
    checks = {}
    root = Path(root)
    expected = {package: version, **policy['rootDependencies']}
    for name, pinned in expected.items():
        try:
            installed = json.loads((root / 'node_modules' / name / 'package.json')
                                   .read_text(encoding='utf-8'))
            checks['version:' + name] = (installed.get('name') == name
                                         and installed.get('version') == pinned)
        except (OSError, ValueError, TypeError):
            checks['version:' + name] = False
    checks['no_stale_bundles'] = all(
        not (root / BUNDLED / name).exists() and not (root / BUNDLED / name).is_symlink()
        for name in policy['rootDependencies'])
    vulnerabilities = None
    try:
        result = runner(['npm', 'audit', '--omit=dev', '--json', '--no-progress'],
                        cwd=root, capture_output=True, text=True, timeout=120)
        counts = json.loads(result.stdout)['metadata']['vulnerabilities']
        severities = ('info', 'low', 'moderate', 'high', 'critical', 'total')
        if any(type(counts.get(key)) is not int or counts[key] < 0 for key in severities):
            raise ValueError('Invalid audit counts')
        vulnerabilities = {key: counts[key] for key in severities}
        checks['npm_audit'] = result.returncode == 0 and all(
            counts[key] == 0 for key in severities)
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        # npm errors may contain private registry credentials or filesystem paths.
        checks['npm_audit'] = False
    return {'ok': all(checks.values()), 'checks': checks,
            'vulnerabilities': vulnerabilities}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', required=True)
    parser.add_argument('--channel', required=True)
    args = parser.parse_args()
    try:
        policy = json.loads(Path(__file__).with_name('security-policy.json')
                            .read_text(encoding='utf-8'))
        version = subprocess.run(['node', '--version'], capture_output=True,
                                 text=True, timeout=10)
        node_ok = version.returncode == 0 and version.stdout.strip() == 'v' + policy['node']
        core = check_installation(args.core, 'openclaw', policy['runtime'], policy)
        channel = check_installation(args.channel, '@openclaw/whatsapp',
                                     policy['channel'], policy)
        report = {'ok': node_ok and core['ok'] and channel['ok'],
                  'node_pinned': node_ok, 'core': core, 'channel': channel}
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        report = {'ok': False, 'error': 'Dependency check unavailable.'}
    print(json.dumps(report))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
