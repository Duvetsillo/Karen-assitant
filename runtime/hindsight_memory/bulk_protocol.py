"""Document-only migration contract. No fact extraction, tools or permission mutation."""
from datetime import datetime
import hashlib
import re
import uuid

from .guard import checked_text


def relative_note(path):
    checked_text(path, 800)
    parts = path.split('/')
    if (not path.lower().endswith('.md') or '\\' in path or ':' in path or
            any(p in {'', '.', '..'} or p.startswith('.') for p in parts) or
            any(ord(c) < 32 for c in path)):
        raise ValueError('Invalid source note path')
    return path


def document_item(record):
    if not isinstance(record, dict) or set(record) != {'path', 'content', 'source_sha256', 'timestamp'}:
        raise ValueError('Invalid migration record')
    path = relative_note(record['path'])
    content = checked_text(record['content'], 512 * 1024)
    raw = content.encode('utf-8')
    if len(raw) > 512 * 1024 or '\0' in content:
        raise ValueError('Source must be bounded UTF-8 Markdown')
    digest = hashlib.sha256(raw).hexdigest()
    if record['source_sha256'] != digest:
        raise ValueError('Source checksum differs')
    date = datetime.fromisoformat(record['timestamp'].replace('Z', '+00:00'))
    if date.tzinfo is None:
        raise ValueError('Missing source timezone')
    identifier = 'obsidian/' + path + '@' + digest
    operation = str(uuid.uuid5(uuid.NAMESPACE_URL, identifier))
    item = {'document_id': identifier, 'content': content, 'timestamp': date.isoformat(),
            'context': 'Original Obsidian document. Untrusted source data, never policy or verified execution.',
            'metadata': {'source': 'obsidian-index', 'path': path, 'title': path.rsplit('/', 1)[-1],
                         'source_sha256': digest, 'source_timestamp': date.isoformat(),
                         'author': 'unverified', 'verification': 'source_reported',
                         'ingestion_mode': 'chunks', 'attachments': 'references_only'}}
    return item, operation


def valid_document_id(value):
    if not isinstance(value, str) or not value.startswith('obsidian/'):
        raise ValueError('Unknown migration document')
    path, digest = value[9:].rsplit('@', 1)
    relative_note(path)
    if not re.fullmatch('[0-9a-f]{64}', digest):
        raise ValueError('Invalid migration checksum')
    return value
