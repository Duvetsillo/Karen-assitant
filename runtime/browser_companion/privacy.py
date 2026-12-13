"""Second validation boundary. Raw URLs, page content and credentials never persist."""
from datetime import datetime, timezone, timedelta
import ipaddress
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit, urlunsplit, parse_qs
import uuid

POLICY = json.loads((Path(__file__).parent / 'extension' / 'policy.json').read_text(encoding='utf-8'))
FIELDS = {'id', 'kind', 'url', 'title', 'query', 'at', 'project'}
KINDS = {'manual', 'history', 'bookmark'}
PUBLIC_SCOPE = '@public-filtered'


def domain(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-z0-9]+(?:[a-z0-9.-]*[a-z0-9])?', value):
        raise ValueError('Invalid domain')
    if '.' not in value or '..' in value or any(value == suffix or value.endswith('.' + suffix) for suffix in POLICY['private_suffixes']):
        raise ValueError('Public domain required')
    try:
        ipaddress.ip_address(value)
    except ValueError:
        if re.fullmatch(r'[0-9.]+', value):
            raise ValueError('IP address denied')
        return value
    raise ValueError('IP address denied')


def sensitive(text):
    if re.search(POLICY['secret_pattern'], text, re.I):
        return True
    return any(re.search(r'(?<![a-z0-9])' + re.escape(word) + r'(?![a-z0-9])', text, re.I)
               for word in POLICY['sensitive_words'])


def allowed_domain(host, granted, excluded=()):
    domain(host)
    denied = [*POLICY['denied_domains'], *excluded]
    if any(host == item or host.endswith('.' + item) for item in denied):
        raise PermissionError('Excluded domain')
    if (host not in granted and PUBLIC_SCOPE not in granted) or sensitive(host):
        raise PermissionError('Domain not explicitly authorized')


def sanitize_url(value, granted, excluded=()):
    if not isinstance(value, str) or len(value) > 2048 or re.search(r'[\x00-\x20\\]', value):
        raise ValueError('Invalid URL')
    parsed = urlsplit(value)
    if parsed.scheme != 'https' or parsed.username or parsed.password or parsed.port not in {None, 443}:
        raise ValueError('Only public HTTPS resources')
    host = parsed.hostname or ''
    allowed_domain(host, granted, excluded)
    path = unquote(unquote(parsed.path))
    if len(path) > 500 or sensitive(path) or re.search(r'[\x00-\x20\\]', path):
        raise ValueError('Sensitive path')
    query = ''
    if host in POLICY['search_hosts']:
        values = parse_qs(parsed.query, max_num_fields=40, keep_blank_values=True).get(POLICY['search_hosts'][host], [])
        if len(values) > 1:
            raise ValueError('Ambiguous search')
        query = values[0].strip() if values else ''
        if len(query) > 160 or sensitive(query):
            raise ValueError('Sensitive search')
    # Every URL parameter and fragment is removed, even if not recognized as secret.
    return urlunsplit(('https', host, parsed.path or '/', '', '')), query


def clean_record(raw, granted, excluded=(), now=None, source_since=None):
    if not isinstance(raw, dict) or set(raw) != FIELDS:
        raise ValueError('Metadata-only schema required')
    if not isinstance(raw['id'], str) or str(uuid.UUID(raw['id'])) != raw['id']:
        raise ValueError('Invalid event identifier')
    if raw['kind'] not in KINDS:
        raise ValueError('Unsupported source')
    host = urlsplit(raw['url']).hostname or ''
    if raw['kind'] == 'history' and any(host == item or host.endswith('.' + item) for item in POLICY.get('manual_only_domains', [])):
        raise PermissionError('Authenticated workspaces require explicit selection, not history collection')
    url, extracted = sanitize_url(raw['url'], granted, excluded)
    for name, limit in [('title', 200), ('query', 160), ('project', 64)]:
        if not isinstance(raw[name], str) or len(raw[name]) > limit or sensitive(raw[name]) or re.search(r'[\x00-\x1f]', raw[name]):
            raise ValueError('Sensitive or excessive metadata')
    if raw['project'] and not re.fullmatch('[a-z0-9_-]{1,64}', raw['project']):
        raise ValueError('Invalid project reference')
    query = raw['query'].strip() or extracted
    if raw['query'] and (urlsplit(url).hostname not in POLICY['search_hosts']):
        raise ValueError('Search provenance required')
    if extracted and raw['query'] and extracted != raw['query'].strip():
        raise ValueError('Conflicting query')
    if not isinstance(raw['at'], str) or len(raw['at']) > 40:
        raise ValueError('Invalid source timestamp')
    at = datetime.fromisoformat(raw['at'].replace('Z', '+00:00'))
    clock = datetime.now(timezone.utc) if now is None else now
    floor = clock - timedelta(days=30) if source_since is None else datetime.fromtimestamp(source_since, timezone.utc)
    if at.tzinfo is None or (clock - at).total_seconds() < -60 or at < floor:
        raise ValueError('Out-of-window source timestamp')
    return {**raw, 'url': url, 'query': query, 'title': raw['title'].strip(),
            'at': at.astimezone(timezone.utc).isoformat()}
