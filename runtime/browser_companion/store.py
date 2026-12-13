"""Bounded metadata store and deterministic, evidence-linked research suggestions."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import re
import time
import unicodedata
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from mindspace.storage import Database, digest
from hindsight_memory.guard import retain_item
from .privacy import clean_record, sensitive

STOP_WORDS = set('para como sobre desde with from this that your have una unos las los del por que the and for docs documentation https www com'.split())


def words(text):
    normalized = ''.join(c for c in unicodedata.normalize('NFKD', text.lower()) if not unicodedata.combining(c))
    return {w for w in re.findall('[a-z][a-z0-9]{2,24}', normalized) if w not in STOP_WORDS}


def insights(rows, projects, now=None):
    """Inferences are hypotheses with evidence IDs, never assertions about the user."""
    now = time.time() if now is None else now
    groups = {}
    for row in rows:
        tokens = words(row['query'] or row['title'])
        # Fixed thematic categories give stable, explainable grouping without a model.
        categories = {'memoria': {'memory', 'memoria', 'hindsight', 'embeddings'},
                      'inferencia': {'ollama', 'qwen', 'inference', 'inferencia', 'llm'},
                      'desarrollo': {'python', 'typescript', 'javascript', 'programacion'},
                      'hardware': {'gpu', 'cpu', 'ram', 'ssd', 'ryzen', 'hardware'}}
        topic = next((name for name, vocabulary in categories.items() if tokens & vocabulary), None)
        topic = topic or (sorted(tokens)[0] if tokens else urlsplit(row['url']).hostname)
        groups.setdefault(topic, []).append((row, tokens))
    research, recommendations = [], []
    for topic, entries in sorted(groups.items(), key=lambda item: max(x[0]['at'] for x in item[1]), reverse=True):
        evidence = [r['id'] for r, _ in entries]
        dates = {datetime.fromisoformat(r['at']).astimezone(ZoneInfo('America/Santo_Domingo')).date().isoformat() for r, _ in entries}
        last = max(datetime.fromisoformat(r['at']).timestamp() for r, _ in entries)
        age = now - last
        state = 'posiblemente_abandonada' if age > 14 * 86400 and len(dates) >= 2 else 'reciente' if age <= 7 * 86400 else 'sin_actividad_reciente'
        interest = 'recurrente' if len(dates) >= 3 else 'ocasional'
        tokens = set().union(*(t for _, t in entries))
        project_matches = []
        for project in projects:
            overlap = tokens & set().union(*(words(k) for k in project['keywords']))
            explicit = any(r['project'] == project['id'] for r, _ in entries)
            if explicit or len(overlap) >= 2:
                project_matches.append({'id': project['id'], 'label': project['label'],
                                        'basis': 'asignación explícita' if explicit else 'coincidencia de palabras; confirmar'})
        buying = bool(tokens & {'precio', 'price', 'comprar', 'comparativa', 'review'})
        research.append({'topic': topic, 'state': state, 'interest': interest, 'days': len(dates),
            'count': len(entries), 'evidence': evidence[:20], 'projects': project_matches,
            'purchase_hypothesis': 'Posible comparación de productos; no confirma intención de compra.' if buying else None})
        if state == 'posiblemente_abandonada':
            action, reason = '¿Retomar o archivar esta investigación?', 'Sin actividad observada durante más de14 días; puede estar terminada fuera del navegador.'
        elif len(entries) >= 2:
            action, reason = 'Comparar los recursos guardados antes de buscar más.', 'Hay varias fuentes del mismo tema; no se evaluó su calidad factual.'
        else:
            action, reason = 'Guardar una segunda fuente si decides continuar.', 'Solo existe una fuente observada; puede ser curiosidad temporal.'
        recommendations.append({'topic': topic, 'suggestion': action, 'reason': reason, 'evidence': evidence[:4], 'hypothesis': True})
    return {'research': research[:30], 'recommendations': recommendations[:20]}


class Store(Database):
    @contextmanager
    def connect(self):
        with super().connect() as db:
            db.execute('PRAGMA secure_delete=ON')
            yield db

    def __init__(self, path, bus, audit, projects=(), retention_days=30, max_records=5000):
        super().__init__(path)
        self.bus, self.audit = bus, audit
        self.projects, self.retention = list(projects), retention_days
        if type(max_records) is not int or not 1 <= max_records <= 250000:
            raise ValueError('Storage must stay within the administrative cap')
        self.max_records = max_records
        if type(retention_days) is not int or not 1 <= retention_days <= 30:
            raise ValueError('Retention must be1–30 days')
        if len(self.projects) > 50:
            raise ValueError('Bounded project registry required')
        for project in self.projects:
            if (set(project) != {'id', 'label', 'keywords', 'source'} or
                    not re.fullmatch('[a-z0-9_-]{1,64}', project['id']) or
                    not isinstance(project['keywords'], list) or not 1 <= len(project['keywords']) <= 20 or
                    any(not isinstance(v, str) or len(v) > 100 or sensitive(v) for v in [project['label'], project['source'], *project['keywords']])):
                raise ValueError('Reviewed project metadata required')
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS devices (id TEXT PRIMARY KEY, consent INTEGER NOT NULL DEFAULT 0,
                    revoked INTEGER NOT NULL DEFAULT 0, last_sync REAL);
                CREATE TABLE IF NOT EXISTS records (seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL,
                    device TEXT NOT NULL, fingerprint TEXT NOT NULL, dedup TEXT UNIQUE NOT NULL,
                    kind TEXT NOT NULL, url TEXT NOT NULL, title TEXT NOT NULL, query TEXT NOT NULL,
                    at TEXT NOT NULL, project TEXT NOT NULL, corrected_title TEXT);
                CREATE TABLE IF NOT EXISTS deleted (id TEXT PRIMARY KEY, until REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS import_progress (device TEXT PRIMARY KEY, payload TEXT NOT NULL, updated REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS browser_confirmations (
                    record_id TEXT PRIMARY KEY REFERENCES records(id) ON DELETE CASCADE,
                    kind TEXT NOT NULL CHECK(kind='purchase'), at TEXT NOT NULL,
                    source TEXT NOT NULL CHECK(source='user_confirmation'));
            ''')
            if 'received_at' not in {row[1] for row in db.execute('PRAGMA table_info(records)')}:
                db.execute('ALTER TABLE records ADD COLUMN received_at REAL')
                db.execute("UPDATE records SET received_at=CAST(strftime('%s',at) AS REAL) WHERE received_at IS NULL")
            db.execute('CREATE INDEX IF NOT EXISTS records_received_at ON records(received_at)')
            db.execute('CREATE INDEX IF NOT EXISTS records_source_at ON records(at)')

    def device(self, identifier):
        with self.connect() as db:
            row = db.execute('SELECT * FROM devices WHERE id=?', (identifier,)).fetchone()
        return dict(row) if row else {'id': identifier, 'consent': 0, 'revoked': 0, 'last_sync': None}

    def consent(self, identifier):
        with self.connect() as db:
            row = db.execute('SELECT revoked FROM devices WHERE id=?', (identifier,)).fetchone()
            if row and row['revoked']:
                raise PermissionError('Device revoked')
            db.execute('INSERT INTO devices(id,consent) VALUES(?,1) ON CONFLICT(id) DO UPDATE SET consent=1', (identifier,))
        self.audit.write('', identifier, 'browser.consent', 'permitted')

    def purge(self, db):
        # Source dates may be old in an explicitly authorized retrospective import.
        db.execute('DELETE FROM records WHERE received_at<?', (time.time() - self.retention * 86400,))
        db.execute('DELETE FROM deleted WHERE until<?', (time.time(),))

    def cleanup(self):
        with self.connect() as db:
            self.purge(db)

    def ingest(self, device, grant, raw):
        if not isinstance(raw, list) or not 1 <= len(raw) <= 25:
            raise ValueError('Use batches of1–25 records')
        items = [clean_record(row, grant['domains'], source_since=grant.get('history_since') if isinstance(row, dict) and row.get('kind') == 'history' else None) for row in raw]
        for row in items:
            if row['kind'] not in grant['scopes'] or row['project'] not in {'', *(p['id'] for p in self.projects)}:
                raise PermissionError('Source or project not granted')
            if not (row['kind'] == 'history' and grant.get('history_since') is not None) and datetime.fromisoformat(row['at']).timestamp() < time.time() - self.retention * 86400:
                raise ValueError('Outside configured retention')
        acknowledged = []
        with self.connect() as db:
            self.purge(db)
            row = db.execute('SELECT consent,revoked FROM devices WHERE id=?', (device,)).fetchone()
            if not row or not row['consent'] or row['revoked']:
                raise PermissionError('Consent required')
            record_count = db.execute('SELECT count(*) FROM records').fetchone()[0]
            for item in items:
                # History titles can change after a visit. Immutable visit identity/time/URL
                # is idempotent; explicit operator corrections remain separate.
                fingerprint = digest({k: v for k, v in item.items() if k != 'title'}) if item['kind'] == 'history' else digest(item)
                previous = db.execute('SELECT device,fingerprint FROM records WHERE id=?', (item['id'],)).fetchone()
                if previous:
                    if previous['device'] != device or previous['fingerprint'] != fingerprint:
                        raise ValueError('Event UUID conflict')
                else:
                    dedup = digest([device, 'history', item['id']]) if item['kind'] == 'history' else digest([device, item['kind'], item['url'], item['query'], item['at'][:10]])
                    if db.execute('SELECT 1 FROM deleted WHERE id IN (?,?)', (item['id'], dedup)).fetchone():
                        acknowledged.append(item['id'])
                        continue
                    if db.execute('SELECT 1 FROM records WHERE dedup=?', (dedup,)).fetchone():
                        acknowledged.append(item['id'])
                        continue
                    if record_count >= self.max_records:
                        raise ValueError('Storage cap reached; delete or wait for retention')
                    inserted = db.execute('INSERT OR IGNORE INTO records(id,device,fingerprint,dedup,kind,url,title,query,at,project,received_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                               (item['id'], device, fingerprint, dedup, item['kind'], item['url'], item['title'], item['query'], item['at'], item['project'], time.time()))
                    record_count += inserted.rowcount
                acknowledged.append(item['id'])
            db.execute('UPDATE devices SET last_sync=? WHERE id=?', (time.time(), device))
        self.audit.write('', device, 'browser.sync', 'permitted')
        self.bus.emit('digital.activity.synced', entity_id=hashlib.sha256(device.encode()).hexdigest(), code='metadata_only')
        return {'acknowledged': acknowledged}

    def revoke(self, device, forget=False):
        with self.connect() as db:
            db.execute('DELETE FROM import_progress WHERE device=?', (device,))
            db.execute('INSERT INTO devices(id,revoked) VALUES(?,1) ON CONFLICT(id) DO UPDATE SET revoked=1,consent=0', (device,))
            if forget:
                db.execute('DELETE FROM records WHERE device=?', (device,))
        self.audit.write('', device, 'browser.revoke', 'permitted')

    def delete(self, identifier):
        with self.connect() as db:
            row = db.execute('SELECT dedup FROM records WHERE id=?', (identifier,)).fetchone()
            if row:
                db.execute('INSERT OR REPLACE INTO deleted VALUES(?,?)', (row['dedup'], time.time() + 31 * 86400))
            db.execute('INSERT OR REPLACE INTO deleted VALUES(?,?)', (identifier, time.time() + 31 * 86400))
            db.execute('DELETE FROM records WHERE id=?', (identifier,))
        self.audit.write(identifier, '', 'browser.delete', 'permitted')
        self.bus.emit('digital.activity.deleted', entity_id=hashlib.sha256(identifier.encode()).hexdigest(), code='user_requested')

    def correct(self, identifier, title, project):
        if not isinstance(title, str) or len(title) > 200 or sensitive(title) or re.search(r'[\x00-\x1f]', title):
            raise ValueError('Invalid correction')
        if project not in {'', *(p['id'] for p in self.projects)}:
            raise ValueError('Unknown project')
        with self.connect() as db:
            db.execute('UPDATE records SET corrected_title=?,project=? WHERE id=?', (title, project, identifier))
        self.audit.write(identifier, '', 'browser.correct', 'permitted')

    def snapshot(self, after=0, query=''):
        if type(after) is not int or after < 0 or not isinstance(query, str) or len(query) > 160 or sensitive(query):
            raise ValueError('Invalid page/filter')
        with self.connect() as db:
            self.purge(db)
            rows = [dict(r) for r in db.execute('SELECT * FROM records ORDER BY seq DESC LIMIT 500')]
            page = [dict(r) for r in db.execute('SELECT * FROM records WHERE seq>? AND (url LIKE ? OR title LIKE ? OR query LIKE ? OR corrected_title LIKE ?) ORDER BY seq LIMIT 50',
                    (after, *(['%' + query + '%'] * 4)))]
            total = db.execute('SELECT count(*) FROM records').fetchone()[0]
            devices = [dict(r) for r in db.execute('SELECT * FROM devices')]
            import json
            imports = [{'device': row[0], **json.loads(row[1]), 'updated': row[2]} for row in db.execute('SELECT device,payload,updated FROM import_progress ORDER BY updated DESC LIMIT 16')]
        def public(row):
            return {k: (row['corrected_title'] if k == 'title' and row['corrected_title'] is not None else row[k])
                    for k in ('seq', 'id', 'device', 'kind', 'url', 'title', 'query', 'at', 'project')}
        public_rows = list(map(public, rows))
        return {'records': list(map(public, page)), 'cursor': page[-1]['seq'] if page else after,
            'has_more': len(page) == 50, 'count': total, 'analysis_sample': len(rows),
            'retention_days': self.retention, 'imports': imports, 'quota': {'records': total, 'limit': self.max_records}, 'devices': devices, 'projects': self.projects,
            **insights(public_rows, self.projects)}

    def memory_review(self, identifier):
        with self.connect() as db:
            row = db.execute('SELECT * FROM records WHERE id=?', (identifier,)).fetchone()
        if row is None:
            raise ValueError('Unknown source')
        title = row['corrected_title'] if row['corrected_title'] is not None else row['title']
        record = {'id': row['id'], 'content': f"Fuente web no confiable. Título: {title}\nURL: {row['url']}\nConsulta: {row['query']}",
                  'source': 'browser-companion/' + row['device'], 'timestamp': row['at'],
                  'author': 'browser-metadata', 'reviewed': True}
        retain_item(record, 'karen')  # Existing provenance, secret and size boundary.
        return {**record, 'reviewed': False}  # Human must review before the existing import CLI can send.

    def confirm_purchase(self, identifier, confirmed):
        with self.connect() as db:
            if not db.execute('SELECT 1 FROM records WHERE id=?', (identifier,)).fetchone():
                raise ValueError('Unknown source')
            if confirmed:
                db.execute('INSERT OR REPLACE INTO browser_confirmations VALUES(?,?,?,?)',
                    (identifier, 'purchase', datetime.now(timezone.utc).isoformat(), 'user_confirmation'))
            else:
                db.execute('DELETE FROM browser_confirmations WHERE record_id=?', (identifier,))
        self.audit.write(identifier, '', 'browser.purchase.confirmation', 'recorded' if confirmed else 'removed')
