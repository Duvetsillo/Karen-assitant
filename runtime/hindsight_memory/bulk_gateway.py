"""Importer and synchronizer access to one document bank, never the operator API."""
import json
import urllib.error
import urllib.request
from urllib.parse import quote, unquote
import uuid

from .bulk_protocol import document_item, valid_document_id


def upstream(handler, path, body=None, method=None):
    request = urllib.request.Request('http://hindsight:8888/v1/default/banks/obsidian/' + path,
        data=None if body is None else json.dumps(body, ensure_ascii=False).encode(), method=method,
        headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + handler.server.upstream_key})
    with urllib.request.urlopen(request, timeout=60) as response:
        raw = response.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            raise ValueError('Migration response exceeds budget')
        return json.loads(raw)


def remove(handler, identifier):
    """Delete one source version and its operation, so that it can return later."""
    path, digest = identifier[9:].rsplit('@', 1)
    operation = str(uuid.uuid5(uuid.NAMESPACE_URL, 'obsidian/' + path + '@' + digest))
    removed = False
    for target in ('documents/' + quote(identifier, safe=''), 'operations/' + operation + '/delete'):
        try:
            upstream(handler, target, method='DELETE')
            removed = True
        except urllib.error.HTTPError as error:
            error.close()
            if error.code != 404:
                raise
    return {'removed': removed}


def handle_migration(handler):
    handler.bank, handler.action = 'obsidian', 'migration'
    principal = handler.authenticate()
    if principal is None:
        handler.reply(401, {'error': 'unauthorized_or_expired'}); return
    if principal not in {'obsidian-importer', 'obsidian-sync'}:
        handler.reply(403, {'error': 'migration_scope_denied'}); return
    parts = handler.path.split('/')
    if parts[1:3] != ['migration', 'obsidian']:
        handler.reply(404, {'error': 'unsupported'}); return
    try:
        if handler.command == 'GET' and len(parts) == 5:
            if parts[3] == 'operations':
                identifier = str(uuid.UUID(parts[4]))
                result = upstream(handler, 'operations/' + identifier)
            elif parts[3] == 'documents':
                identifier = valid_document_id(unquote(parts[4]))
                result = upstream(handler, 'documents/' + quote(identifier, safe=''))
            else:
                handler.reply(404, {'error': 'unsupported'}); return
        elif handler.command == 'DELETE' and len(parts) == 5 and parts[3] == 'documents':
            if principal != 'obsidian-sync':
                handler.reply(403, {'error': 'migration_scope_denied'}); return
            result = remove(handler, valid_document_id(unquote(parts[4])))
        elif handler.command == 'POST' and parts[3:] == ['retain']:
            length = int(handler.headers.get('Content-Length', '0'))
            if not 0 < length <= 768 * 1024 or handler.headers.get('Transfer-Encoding'):
                raise ValueError('Invalid migration size')
            item, operation = document_item(json.loads(handler.rfile.read(length)))
            # Fail closed if an administrator changes the bank's processing mode.
            config = upstream(handler, 'config')['config']
            if (config.get('retain_extraction_mode') != 'chunks' or config.get('enable_observations') or
                    config.get('enable_auto_consolidation')):
                handler.reply(409, {'error': 'document_only_configuration_required'}); return
            result = upstream(handler, 'memories', {'items': [item], 'async': True, 'operation_id': operation})
        else:
            handler.reply(404, {'error': 'unsupported'}); return
        handler.reply(200, result)
    except urllib.error.HTTPError as error:
        code = error.code; error.close()
        handler.reply(code if code in {400, 404, 409, 422, 429} else 503, {'error': 'migration_upstream_rejected'})
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
        handler.reply(400, {'error': 'invalid_or_sensitive_document'})
    except OSError:
        handler.reply(503, {'error': 'migration_unavailable'})
