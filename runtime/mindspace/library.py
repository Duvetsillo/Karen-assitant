"""Read-only catalogue projections; no indexing, inference or permission mutation."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3

from .storage import Database, identifier

class ObsidianIndex:
    """Reuse an existing index only when its original scope configuration matches."""
    def __init__(self, config, index):
        self.config, self.index = Path(config), Path(index)

    def policy(self):
        from karen_core2.obsidian import ObsidianManager

        for path in (self.config, self.index):
            if str(path).startswith(('\\\\', '//')):
                raise PermissionError('Local integration required')
            ObsidianManager._no_links(path)
            if not path.is_file():
                raise PermissionError('Existing integration unavailable')
        if self.config.stat().st_size > 16000:
            raise PermissionError('Invalid original configuration')
        config = json.loads(self.config.read_text(encoding='utf-8'))
        if not isinstance(config, dict) or set(config) != {'vault', 'scopes'}:
            raise PermissionError('Invalid original configuration')
        vault = Path(config['vault'])
        if str(vault).startswith(('\\\\', '//')) or not vault.is_absolute() or not vault.is_dir() or not isinstance(config['scopes'], list):
            raise PermissionError('Invalid original scope')
        ObsidianManager._no_links(vault)
        scopes = tuple(ObsidianManager._relative(s) for s in config['scopes'])
        if not scopes:
            raise PermissionError('No authorized folders')
        with closing(self.connect()) as db:
            rows = dict(db.execute('SELECT key,value FROM obsidian_meta WHERE key IN (\'version\',\'config\')'))
        if rows.get('version') != '1' or json.loads(rows.get('config', 'null')) != [str(vault.resolve()), list(scopes)]:
            raise PermissionError('Original scope and index disagree')
        return vault.resolve(), scopes

    def connect(self):
        connection = sqlite3.connect(self.index.resolve().as_uri() + '?mode=ro', uri=True, timeout=2)
        connection.execute('PRAGMA query_only=ON')
        return connection

    def allowed(self, name, policy):
        from karen_core2.obsidian import ObsidianManager

        vault, scopes = policy
        name = ObsidianManager._relative(name)
        if not name.lower().endswith('.md') or not any(name.startswith(s + '/') for s in scopes):
            raise PermissionError('Outside original scope')
        path = vault.joinpath(*name.split('/'))
        ObsidianManager._no_links(path)
        if not path.is_file() or path.stat().st_nlink != 1 or not path.resolve().is_relative_to(vault):
            raise PermissionError('Invalid note')
        return name

    @staticmethod
    def escape(value):
        return value.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')

    def search(self, query, offset):
        policy = self.policy()
        clauses = ' OR '.join("path LIKE ? ESCAPE '\\'" for _ in policy[1])
        params = [self.escape(scope) + '/%' for scope in policy[1]]
        # Scope filtering happens in SQL before pagination; no vault is sent to the browser.
        sql = ('SELECT path FROM obsidian_notes WHERE (' + clauses +
               ") AND (path LIKE ? ESCAPE '\\' OR body LIKE ? ESCAPE '\\') ORDER BY path LIMIT 21 OFFSET ?")
        pattern = '%' + self.escape(query) + '%'
        with closing(self.connect()) as db:
            rows = db.execute(sql, [*params, pattern, pattern, offset]).fetchall()
        items = []
        for (name,) in rows[:20]:
            try:
                name = self.allowed(name, policy)
            except (ValueError, PermissionError, OSError):
                continue
            items.append({'id': name, 'title': Path(name).stem, 'path': name,
                          'provenance': 'Obsidian · índice existente autorizado'})
        return {'state': 'connected', 'items': items, 'next': offset + 20 if len(rows) > 20 else None}

    def preview(self, name):
        name = self.allowed(name, self.policy())
        with closing(self.connect()) as db:
            row = db.execute('SELECT substr(body,1,4000) FROM obsidian_notes WHERE path=?', (name,)).fetchone()
        if row is None:
            raise PermissionError('Note unavailable')
        return {'text': row[0], 'provenance': 'Obsidian · vista previa indexada', 'path': name}


class LibraryCatalog:
    def __init__(self, *, obsidian=None, archive=None):
        self.sources = {'obsidian': obsidian, 'archive': archive}

    @classmethod
    def from_environment(cls, archive=None):
        index, config = os.getenv('MINDSPACE_OBSIDIAN_INDEX'), os.getenv('KAREN_OBSIDIAN_CONFIG')
        return cls(obsidian=ObsidianIndex(config, index) if config and index else None, archive=archive)

    def search(self, source, query='', offset=0):
        if source not in self.sources or not isinstance(query, str) or len(query) > 120 or type(offset) is not int or not 0 <= offset <= 100000:
            raise ValueError('Invalid catalogue request')
        provider = self.sources[source]
        if provider is None:
            return {'source': source, 'state': 'not_connected', 'items': [], 'next': None}
        try:
            result = provider.search(query, offset)
            return {'source': source, **result}
        except (PermissionError, OSError, ValueError, sqlite3.Error, TypeError, KeyError):
            return {'source': source, 'state': 'denied', 'items': [], 'next': None}

    def preview(self, source, identifier):
        if source not in self.sources or not isinstance(identifier, str) or not 0 < len(identifier) <= 800:
            raise ValueError('Invalid preview')
        if self.sources[source] is None:
            raise PermissionError('Source not connected')
        try:
            return self.sources[source].preview(identifier)
        except (OSError, ValueError, sqlite3.Error, KeyError, TypeError) as exc:
            raise PermissionError('Preview not authorized') from exc


class ProjectArchive(Database):
    """Read-only projection of completed project outputs for the Core operator."""

    def search(self, query, offset):
        pattern = '%' + ObsidianIndex.escape(query) + '%'
        with self.connect() as db:
            rows = db.execute("""
                SELECT t.project,t.id,p.objective,json_extract(t.spec,'$.context') AS title,
                       CASE WHEN json_valid(t.result) THEN json_extract(t.result,'$.coverage') END AS coverage
                FROM work_tasks t JOIN work_projects p ON p.id=t.project
                WHERE t.state='complete' AND (
                    p.objective LIKE ? ESCAPE '\\' OR json_extract(t.spec,'$.context') LIKE ? ESCAPE '\\'
                )
                ORDER BY t.rowid DESC LIMIT 21 OFFSET ?
            """, (pattern, pattern, offset)).fetchall()
        items = [{'id': row['project'] + '/' + row['id'], 'title': row['title'], 'path': row['objective'],
                  'provenance': 'Ensayo sintético' if row['coverage'] == 'synthetic_partial'
                  else 'Resultado confirmado del proyecto'} for row in rows[:20]]
        return {'state': 'connected', 'items': items, 'next': offset + 20 if len(rows) > 20 else None}

    def preview(self, key):
        project, task = map(identifier, key.split('/'))
        with self.connect() as db:
            row = db.execute("""
                SELECT t.result,p.objective FROM work_tasks t JOIN work_projects p ON p.id=t.project
                WHERE t.project=? AND t.id=? AND t.state='complete'
            """, (project, task)).fetchone()
        if row is None:
            raise PermissionError('Project output unavailable')
        text, provenance = row['result'], 'Resultado confirmado del proyecto'
        try:
            result = json.loads(text)
        except ValueError:
            result = None
        if isinstance(result, dict) and result.get('coverage') == 'synthetic_partial':
            provenance = 'Ensayo sintético'
            if isinstance(result.get('report'), str):
                text = result['report']
        return {'text': text, 'path': row['objective'], 'provenance': provenance}
