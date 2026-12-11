"""Synthetic saved records and scoped notes, exclusively for local browser QA."""
import json
from karen_core2.obsidian import ObsidianManager
from mindspace.library import LibraryCatalog, ObsidianIndex


class ArchiveFixture:
    def search(self, query, offset):
        rows = [{'id': 'proposal-fixture', 'title': 'Propuesta sintética', 'date': '2026-12-11',
                 'author': 'Aqua (QA)', 'provenance': 'Archivo Mindspace · fixture local separado'}]
        rows = [r for r in rows if query.casefold() in r['title'].casefold()]
        return {'state': 'connected', 'items': rows[offset:offset+20], 'next': None}

    def preview(self, identifier):
        if identifier != 'proposal-fixture':
            raise PermissionError('No authorized fixture')
        return {'text': 'Propuesta de prueba. No es una actividad real de un agente.'}


def catalogue(root):
    vault = root / 'vault'
    (vault / 'Allowed').mkdir(parents=True)
    (vault / 'Denied').mkdir()
    for i in range(24):
        (vault / 'Allowed' / f'Library-{i:02}.md').write_text('Contenido sintético autorizado ' + str(i), encoding='utf-8')
    (vault / 'Denied' / 'Hidden.md').write_text('Not authorized fixture')
    index = root / 'obsidian.sqlite'
    manager = ObsidianManager(vault, ['Allowed'], index)
    manager.reindex()
    manager.close()
    config = root / 'obsidian.json'
    config.write_text(json.dumps({'vault': str(vault), 'scopes': ['Allowed']}))
    return LibraryCatalog(obsidian=ObsidianIndex(config, index), archive=ArchiveFixture())
