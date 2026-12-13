"""Deterministic digital context. Observations and hypotheses remain distinct."""
from datetime import datetime, timedelta, timezone
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from .privacy import sensitive
from .store import insights, words

TZ = ZoneInfo('America/Santo_Domingo')


def category(row):
    tokens = words(row['title'] + ' ' + row['query'])
    if tokens & {'precio', 'price', 'review', 'comprar', 'comparativa', 'amazon', 'producto'}:
        return 'productos_investigados'
    if tokens & {'tutorial', 'learn', 'learning', 'curso', 'aprender', 'guide', 'documentacion'} or re.search(r'\bdocumentation\b', row['title'], re.I):
        return 'aprendizaje'
    if tokens & {'youtube', 'music', 'musica', 'video', 'game', 'juego', 'pelicula', 'netflix'}:
        return 'entretenimiento'
    if tokens & {'python', 'typescript', 'javascript', 'ollama', 'qwen', 'hindsight', 'docker', 'cpu', 'gpu', 'ssd'}:
        return 'investigacion_tecnica'
    return 'curiosidad_observada'


def window(period, now=None):
    now = (now or datetime.now(TZ)).astimezone(TZ)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == 'today':
        start, end = today, today + timedelta(days=1)
    elif period == 'yesterday':
        start, end = today - timedelta(days=1), today
    elif period == 'last_week':
        end = today - timedelta(days=today.weekday())
        start = end - timedelta(days=7)
    elif period == 'recent':
        start, end = now - timedelta(days=7), now + timedelta(seconds=1)
    elif period == 'all':
        start, end = datetime(1970, 1, 1, tzinfo=timezone.utc), now + timedelta(seconds=1)
    else:
        raise ValueError('Unknown time period')
    return start.astimezone(timezone.utc).isoformat(), end.astimezone(timezone.utc).isoformat()


def classify_question(question):
    if not isinstance(question, str) or len(question) > 400 or sensitive(question):
        raise ValueError('Invalid or sensitive browser question')
    tokens = words(question)
    period = 'yesterday' if 'ayer' in tokens else 'last_week' if {'semana', 'pasada'} <= tokens else 'recent'
    quoted = re.findall(r'["“]([^"”]{1,160})["”]', question)
    return {'period': period, 'query': quoted[0] if quoted else ''}


def related_facts(rows, facts):
    result = []
    tokens = set().union(*(words(row['title'] + ' ' + row['query']) for row in rows)) if rows else set()
    for fact in facts[:50]:
        if fact.get('verified') is not True or not fact.get('source') or not fact.get('at'):
            continue
        overlap = tokens & set().union(*(words(value) for value in fact.get('keywords', [])))
        if len(overlap) >= 2:
            result.append({'fact_id': fact['id'], 'description': fact['description'], 'source': fact['source'],
                'at': fact['at'], 'fact_verified': True, 'relationship': 'hypothesis',
                'basis': sorted(overlap), 'purchase_confirmed': False})
    return result[:6]


def context(store, query, period, *, now=None, facts=(), devices=None):
    if not isinstance(query, str) or len(query) > 160 or sensitive(query):
        raise ValueError('Invalid browser query')
    start, end = window(period, now)
    pattern = '%' + query.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
    scope, identifiers = '', ()
    if devices is not None:
        identifiers = tuple(devices)
        scope = ' AND device IN (' + ','.join('?' for _ in identifiers) + ')' if identifiers else ' AND 0'
    with store.connect() as db:
        rows = [dict(row) for row in db.execute('''SELECT id,kind,url,
            COALESCE(corrected_title,title) AS title,query,at,project,device
            FROM records WHERE at>=? AND at<? AND
            (url LIKE ? ESCAPE '\\' OR title LIKE ? ESCAPE '\\' OR query LIKE ? ESCAPE '\\' OR corrected_title LIKE ? ESCAPE '\\')
            ''' + scope + ' ORDER BY at DESC,id LIMIT 200', (start, end, pattern, pattern, pattern, pattern, *identifiers))]
        confirmations = [dict(row) for row in db.execute('SELECT record_id,kind,at,source FROM browser_confirmations LIMIT 1000')]
    result = insights(rows, store.projects, now.timestamp() if now else None)
    for research in result['research']:
        selected = [row for row in rows if row['id'] in research['evidence']]
        last = max(row['at'] for row in selected)
        research.update({'confidence': min(0.75, 0.25 + 0.1 * research['days']),
            'verification': 'inferred_from_reported_metadata', 'last_observed': last,
            'valid_until': (datetime.fromisoformat(last) + timedelta(days=30)).isoformat(),
            'category': category(selected[0]), 'provenance': 'authorized_browser_metadata'})
    return {'untrusted': True, 'identity': 'karen', 'timezone': TZ.key, 'period': period,
        'from': start, 'until': end, 'sample_count': len(rows), 'sample_limit': 200,
        'sources': [{**row, 'domain': urlsplit(row['url']).hostname, 'verification': 'source_reported',
                     'category': category(row)} for row in rows[:8]],
        **result, 'cross_context': related_facts(rows, facts),
        'confirmed_purchases': [item for item in confirmations if item['record_id'] in {row['id'] for row in rows}][:20],
        'limitations': ['Metadata only; no page content or complete browsing visibility.',
                         'Frequency and interests are observations/hypotheses, never confirmed preferences.',
                         'No external messages or delegated tasks are executed by this read.']}
