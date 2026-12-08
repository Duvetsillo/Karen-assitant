"""Install a narrow, reversible native memory-core hook; no configuration changes."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess


def patched(source):
    anchor = 'api.registerTool((ctx) => createLazyMemorySearchTool(resolveMemoryToolOptions(ctx, host)), { names: ["memory_search"] });'
    replacement = '''const karenRecall = createRecallBridge(api, (ctx) => createLazyMemorySearchTool(resolveMemoryToolOptions(ctx, host)));
        api.registerTool(karenRecall.factory, { names: ["memory_search"] });
        karenRecall.register();'''
    if 'const karenRecall = createRecallBridge(' in source:
        return source
    if source.count(anchor) != 1:
        raise ValueError('Unsupported memory-core entry; expected exactly one registration')
    return 'import { createRecallBridge } from "./karen-pre-recall.mjs";\n' + source.replace(anchor, replacement)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--entry', type=Path, required=True)
    parser.add_argument('--node', default='/opt/karen-node/bin/node')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    original = args.entry.read_text()
    updated = patched(original)
    helper = Path(__file__).with_name('karen-pre-recall.mjs')
    subprocess.run([args.node, '--check', str(helper)], check=True)
    if not args.apply:
        print('Supported entry; helper syntax valid; no changes')
        return
    backup = Path('/var/backups/karen') / ('memory-recall-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    backup.mkdir(parents=True)
    shutil.copy2(args.entry, backup / args.entry.name)
    target = args.entry.with_name(helper.name)
    if target.exists():
        shutil.copy2(target, backup / helper.name)
    candidate = args.entry.with_name('karen-recall-candidate.js')
    try:
        candidate.write_text(updated)
        subprocess.run([args.node, '--check', str(candidate)], check=True)
        shutil.copy2(helper, target)
        args.entry.write_text(updated)
    finally:
        candidate.unlink(missing_ok=True)
    print(f'Installed; backup={backup}; gateway restart required')


if __name__ == '__main__':
    main()
