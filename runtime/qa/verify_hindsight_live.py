"""Run inside the services Docker guest. Synthetic isolated acceptance, no native-memory migration."""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import time
import urllib.error
import urllib.request
import uuid

ROOT = Path('/opt/karen-hindsight')
BANK = 'qa-hindsight-20261212'


def main():
    environment = dict(line.split('=', 1) for line in (ROOT / '.env').read_text().splitlines() if '=' in line)
    container = subprocess.check_output(['docker', 'compose', 'ps', '-q', 'hindsight'], cwd=ROOT, text=True).strip()
    network = json.loads(subprocess.check_output(['docker', 'inspect', container], text=True))[0]['NetworkSettings']['Networks']
    address = next(iter(network.values()))['IPAddress']
    base = 'http://' + address + ':8888'
    report = {'synthetic_only': True, 'started': time.time(), 'phase': 'readiness', 'calls': []}

    def save():
        (ROOT / 'acceptance.json').write_text(json.dumps(report, indent=2, ensure_ascii=False))

    def request(path, body=None, method=None):
        started = time.monotonic()
        wire = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
            headers={'Authorization': 'Bearer ' + environment['API_KEY'], 'Content-Type': 'application/json'},
            method=method)
        try:
            with urllib.request.urlopen(wire, timeout=300) as response:
                value = json.load(response)
            report['calls'].append({'path': path, 'seconds': round(time.monotonic() - started, 3)})
            save()
            return value
        except urllib.error.HTTPError as error:
            detail = error.read(1000).decode(errors='replace')
            error.close()
            raise RuntimeError(str(error.code) + ': ' + detail) from None

    try:
        save()
        request('/health')
        prefix = '/v1/default/banks/'
        # Existing inhabitants are read-only during acceptance. Setup is separate.
        for name in ['karen', 'aqua', 'rebecca', 'shared']:
            configuration = request(prefix + name + '/config')['config']
            if configuration.get('enable_observations') or configuration.get('enable_auto_consolidation'):
                raise RuntimeError('Automatic consolidation is enabled; inspect configuration')
        request(prefix + BANK, {'name': BANK}, 'PUT')
        request(prefix + BANK + '/config', {'updates': {
                'enable_observations': False, 'enable_auto_consolidation': False,
                'enable_temporal_retrieval': False, 'mcp_enabled_tools': ['recall']}}, 'PATCH')
        report['phase'] = 'retain'; save()
        content = ('Corpus sintético de aceptación. El proyecto Faro utiliza PostgreSQL en el puerto 9472. '
                   'Nadia es responsable del proyecto Faro. La revisión de Faro será el 18 de diciembre de 2026. '
                   'Faro no utiliza MongoDB.')
        document = hashlib.sha256(content.encode()).hexdigest()
        operation = str(uuid.uuid5(uuid.NAMESPACE_URL, 'hindsight-acceptance:' + document))
        body = {'items': [{'content': content, 'document_id': document, 'timestamp': '2026-12-12T12:00:00-04:00',
                          'metadata': {'source': 'qa:synthetic', 'author': 'acceptance', 'sha256': document}}],
                'async': True, 'operation_id': operation}
        report['retain_ack'] = request(prefix + BANK + '/memories', body)
        # Same UUID after a lost acknowledgement must not schedule another operation.
        report['retain_duplicate'] = request(prefix + BANK + '/memories', body)
        deadline = time.monotonic() + 900
        while time.monotonic() < deadline:
            state = request(prefix + BANK + '/operations/' + operation)
            report['operation'] = state; save()
            if state.get('status') in {'completed', 'failed', 'cancelled'}:
                break
            time.sleep(5)
        if report['operation'].get('status') != 'completed':
            raise RuntimeError('Synthetic extraction did not complete')
        report['phase'] = 'recall'; save()
        recalls = []
        queries = [('¿Qué base de datos y puerto utiliza Faro?', ['postgresql', '9472']),
                   ('¿Quién es responsable del proyecto Faro?', ['nadia']),
                   ('¿Cuándo es la revisión de Faro?', ['18', '2026']),
                   ('¿Utiliza MongoDB el proyecto Faro?', ['no', 'mongodb'])]
        baseline = sqlite3.connect(':memory:')
        baseline.execute('CREATE VIRTUAL TABLE facts USING fts5(content)')
        baseline.execute('INSERT INTO facts VALUES (?)', (content,))
        started = time.perf_counter()
        baseline_rows = baseline.execute("SELECT content FROM facts WHERE facts MATCH 'Faro' LIMIT 3").fetchall()
        report['baseline_fts_ms'] = round((time.perf_counter() - started) * 1000, 3)
        report['baseline_fts_rows'] = len(baseline_rows)
        report['baseline_fts_scope'] = 'Synthetic reference only, not production before/after'
        baseline.close()
        for query, expected in queries:
            result = request(prefix + BANK + '/memories/recall', {'query': query, 'budget': 'low', 'max_tokens': 512})
            text = ' '.join(row.get('text', '') for row in result.get('results', [])).lower()
            recalls.append({'query': query, 'expected_present': all(word in text for word in expected), 'response': result})
        report['recalls'] = recalls
        report['expected_query_hits'] = sum(item['expected_present'] for item in recalls)
        report['query_count'] = len(recalls)
        if report['expected_query_hits'] != len(recalls):
            raise RuntimeError('Synthetic retrieval acceptance failed')
        report['phase'] = 'reflect'; save()
        report['reflect'] = request(prefix + BANK + '/reflect', {
            'query': '¿Qué base de datos y puerto usa Faro? Cita evidencia.', 'budget': 'low',
            'max_tokens': 512, 'fact_types': ['world', 'experience'],
            'exclude_mental_models': True, 'include': {'facts': {}}})
        report['reflect_grounded'] = all(word in report['reflect'].get('text', '').lower()
                                         for word in ['postgresql', '9472'])
        if not report['reflect_grounded']:
            raise RuntimeError('Reflect did not ground its answer in the stored facts')
        report['configuration'] = request(prefix + BANK + '/config')
        report['document'] = document
        report['phase'] = 'complete'; report['finished'] = time.time(); save()
        print(json.dumps({'phase': report['phase'], 'expected_query_hits': report['expected_query_hits'],
                          'query_count': report['query_count'], 'report': str(ROOT / 'acceptance.json')}))
    except Exception as error:
        report['error'] = str(error)[:1200]; report['failed_at'] = time.time(); save()
        print(json.dumps({'phase': report['phase'], 'error': report['error']}))
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
