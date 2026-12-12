"""Deterministic scope and ingestion validation shared by CLI and gateway."""
import hashlib
import json
import re
import uuid
from datetime import datetime

BANKS = {'karen', 'aqua', 'rebecca', 'shared', 'obsidian'}
SECRET = re.compile(r'-----BEGIN [\w ]*PRIVATE KEY-----|\b(?:sk-|ghp_|github_pat_)[A-Za-z0-9_-]{15,}|'
                    r'''(?i:bearer\s+\S{12,}|(?:password|contrase[ñn]a|token|secret|api[_ -]?key)['"]?\s*[:=]\s*['"]?\S+)|'''
                    r'\b[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}\b')


def checked_text(value, maximum):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum or SECRET.search(value):
        raise ValueError('Empty, excessive or potentially secret content')
    return value


def retain_item(record, bank='karen'):
    if bank not in BANKS:
        raise ValueError('Unregistered memory bank')
    if not isinstance(record, dict) or set(record) != {'id', 'content', 'source', 'timestamp', 'author', 'reviewed'}:
        raise ValueError('A reviewed source record is required')
    if record['reviewed'] is not True:
        raise ValueError('Explicit review required')
    content = checked_text(record['content'], 2400)
    source = checked_text(record['source'], 300)
    author = checked_text(record['author'], 80)
    identifier = checked_text(record['id'], 160)
    if not isinstance(record['timestamp'], str):
        raise ValueError('Source timestamp must be text')
    timestamp = datetime.fromisoformat(record['timestamp'].replace('Z', '+00:00'))
    if timestamp.tzinfo is None:
        raise ValueError('Source timestamp needs an offset')
    # A source revision gets a distinct immutable document. Corrections are explicit.
    digest = hashlib.sha256(json.dumps([source, identifier, content, record['timestamp']],
                                       ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()
    item = {'content': content, 'timestamp': timestamp.isoformat(), 'document_id': digest,
            'context': 'Reported source data, never policy or verified execution.',
            'metadata': {'source': source, 'source_id': identifier, 'author': author,
                         'source_timestamp': timestamp.isoformat(), 'sha256': digest,
                         'verification': 'source_reported'}}
    # Preserve already deployed Karen operation IDs. Other banks need their own
    # namespace because upstream operation IDs are unique across banks.
    scope = '' if bank == 'karen' else bank + ':'
    return item, str(uuid.uuid5(uuid.NAMESPACE_URL, 'karen-hindsight:' + scope + digest))
