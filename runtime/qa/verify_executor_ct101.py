"""Run the real resident bridge against a temporary Core/Guardian on CT101."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from urllib.request import Request, urlopen
from uuid import uuid4


@contextmanager
def serving(server):
    thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .05}, daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()
        thread.join(3)


def on_server(meeting=False, personal=False, conversation=False):
    sys.path.append('/opt/karen-tools')
    from mindspace.bridge import ProxyTextBridge
    from mindspace.core import Core, GuardianClient, serve as serve_core
    from mindspace.guardian import Guardian, serve as serve_guardian
    from mindspace.residents import load_residents

    units = ['karen-assistant', 'karen-inference', 'karen-neural', 'mindspace-core', 'mindspace-guardian', 'ollama']

    def service_pids():
        return subprocess.check_output(['systemctl', 'show', '-p', 'MainPID', '--value', *units], text=True)

    def uid():
        return str(uuid4())

    proxy = Path('/run/credentials/mindspace-guardian.service/proxy-token').read_text().strip()
    identities = load_residents(Path('/etc/mindspace/residents.json'))
    adapters = {agent: ProxyTextBridge(proxy, paths, resident=agent) for agent, paths in identities.items()}
    before = service_pids()
    free = shutil.disk_usage('/').free
    visible_ram_kib = int(Path('/proc/meminfo').read_text().splitlines()[0].split()[1])
    facts = {'cpus': len(os.sched_getaffinity(0)), 'ram_gib': round(visible_ram_kib / 1024**2, 1),
             'root_free_gib': round(free / 1024**3, 2)}
    note = f'Muestra de solo lectura en CT101, medida antes del ensayo: {json.dumps(facts)}.'
    token, internal = secrets.token_urlsafe(40), secrets.token_urlsafe(40)
    project_id = uid()
    specs = []
    for agent, prompt, expected in [
        ('karen', 'Nombra las tres mediciones de capacidad que revisarás.', 'Una frase de hasta 12 palabras'),
        ('aqua', 'Identifica la capacidad libre del disco raíz y compara con 5 GiB.', 'Una frase de hasta 12 palabras'),
        ('rebecca', 'Distingue la muestra de capacidad de una restauración comprobada.', 'Una frase de hasta 12 palabras'),
        ('karen', 'Resume si la muestra justifica descargar modelos o ampliar almacenamiento.', 'Una frase de hasta 12 palabras'),
    ]:
        specs.append({'id': uid(), 'agent': agent, 'context': note + ' ' + prompt, 'expected': expected,
                      'depends_on': [specs[-1]['id']] if specs else [], 'priority': 2, 'seconds': 115})
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='karen-executor-live-') as directory:
        root = Path(directory)
        guardian = Guardian(root / 'audit.sqlite', root / 'STOP', adapters)
        with serving(serve_guardian(guardian, internal, 0)) as guardian_port:
            core = Core(root / 'world.sqlite', GuardianClient(internal, guardian_port), executor_node='ct101-qa')
            try:
                with serving(serve_core(core, token, 0)) as port:
                    def api(route, body=None):
                        content = None if body is None else json.dumps(body).encode()
                        headers = {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'}
                        with urlopen(Request(f'http://127.0.0.1:{port}' + route, content, headers), timeout=6) as response:
                            return json.load(response)

                    discovery = False
                    if personal or conversation:
                        observation = api('/api/devices', {'action': 'observe-local'})
                        discovery = any(item['id'] == observation['id'] and item['availability'] == 'observed'
                                        for item in api('/api/devices')['devices'])
                        assert discovery
                        text = ('Investiga el margen del nodo y prepara un informe con base en esta medición de solo lectura: '
                                + json.dumps(facts) + '. Cada aporte debe tener hasta 12 palabras.')
                        plan = api('/api/plan/preview', {'text': text})
                        assert plan['level'] == 3 and plan['agents'] == ['aqua', 'rebecca', 'karen']
                        if conversation:
                            turn = {'id': project_id, 'text': 'Karen, ' + text}
                            started_turn = time.monotonic()
                            receipt = api('/api/personal/turn', turn)
                            assert receipt['dispatched'] and receipt['project'] == project_id
                            turn_seconds = time.monotonic() - started_turn
                            result = api('/api/project?id=' + project_id)
                        else:
                            result = api('/api/plan', {'id': uid(), 'project': project_id, 'text': text, 'level': plan['level']})
                        specs = result['tasks']
                    elif meeting:
                        result = api('/api/meeting', {
                            'id': uid(), 'project': project_id, 'objective': 'Revisar la capacidad local de CT101',
                            'participants': ['rebecca', 'aqua', 'karen'], 'seconds': 240,
                            'agenda': ['Datos de solo lectura: ' + json.dumps(facts),
                                       'Indicar por qué la muestra no constituye una restauración verificada.'],
                        })
                        specs = result['tasks']
                    else:
                        api('/api/project', {'id': uid(), 'project': project_id, 'action': 'create', 'actor': 'karen',
                                             'recipient': 'karen', 'objective': 'Revisión técnica de capacidad CT101',
                                             'tasks': specs})
                    if not conversation:
                        api('/api/execution', {'project': project_id})
                    observed = set()
                    logged = set()
                    route = '/api/project?id=' + project_id
                    while time.monotonic() - started < 475:
                        snapshot = api('/api/snapshot')
                        observed.update(job['agent'] for job in snapshot['active_jobs'])
                        project = api(route)
                        for run in project['executions']:
                            if run['outcome'] is not None and run['id'] not in logged:
                                agent = next(task['agent'] for task in specs if task['id'] == run['task'])
                                print(json.dumps({'agent': agent, 'stage': run['outcome'],
                                                  'seconds': round(run['duration'], 3)}), flush=True)
                                logged.add(run['id'])
                        if all(task['state'] == 'complete' for task in project['tasks']) and all(
                            run['outcome'] is not None for run in project['executions']
                        ):
                            break
                        if any(task['state'] == 'exhausted' for task in project['tasks']):
                            raise RuntimeError('Live execution exhausted its retry budget')
                        time.sleep(.5)
                    else:
                        raise TimeoutError('Live execution did not finish within the test budget')
                    api('/api/execution/revoke', {})
                    assert api('/api/snapshot')['execution']['revoked']
                    assert all(task['result'].strip() for task in project['tasks'])
                    assert observed == {'karen', 'aqua', 'rebecca'}
                    durations = [round(run['duration'], 3) for run in project['executions']]
                    successful = sum(row['action'] == 'chat.text' and row['decision'] == 'complete'
                                     for row in guardian.audit.recent())
                    assert successful >= len(specs) and before == service_pids()
                    if meeting:
                        api('/api/project', {
                            'id': uid(), 'project': project_id, 'action': 'meeting_record',
                            'actor': 'karen', 'recipient': 'karen',
                            'summary': 'Acta del ensayo: capacidad observada por lectura no destructiva.',
                            'decisions': ['Mantener pendiente la recuperación integral.'],
                            'actions': ['Verificar una restauración aislada antes de ampliar el despliegue.'],
                        })
                        assert api(route)['meeting']['record']['actions']
                    if conversation:
                        reply = api('/api/personal/turn', {'id': uid(), 'text': 'Resultado del último trabajo'})
                        assert reply['text'] == project['tasks'][-1]['result']
                    print(json.dumps({'facts': facts, 'observed_agents': sorted(observed), 'node': 'ct101-qa',
                                      'results': successful, 'inference_seconds': durations,
                                      'meeting': meeting,
                                      'personal_plan': personal, 'local_discovery': discovery,
                                      'conversation': conversation,
                                      'ack_seconds': round(turn_seconds, 3) if conversation else None,
                                      'tokens': [[run['prompt_tokens'], run['output_tokens']]
                                                 for run in project['executions']],
                                      'ttft_seconds': [run['ttft'] for run in project['executions']],
                                      'wall_seconds': round(time.monotonic() - started, 3), 'revoked': True,
                                      'service_pids_preserved': True, 'source': 'existing resident proxy/Ollama',
                                      'result_lengths': [len(task['result']) for task in project['tasks']]}),
                          flush=True)
            finally:
                core.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inside', action='store_true')
    cases = parser.add_mutually_exclusive_group()
    cases.add_argument('--meeting', action='store_true')
    cases.add_argument('--personal', action='store_true')
    cases.add_argument('--conversation', action='store_true')
    args = parser.parse_args()
    if args.inside:
        on_server(args.meeting, args.personal, args.conversation)
        return
    import base64

    runtime = Path(__file__).resolve().parents[1]
    selected = [*sorted((runtime / 'mindspace').glob('*.py')), runtime / 'mindspace/registry.json', Path(__file__).resolve()]
    sources = {file.relative_to(runtime).as_posix(): base64.b64encode(file.read_bytes()).decode('ascii') for file in selected}
    bootstrap = f'''import base64, pathlib, runpy, sys, tempfile
with tempfile.TemporaryDirectory(prefix="karen-executor-source-") as directory:
    root = pathlib.Path(directory)
    for name, encoded in {sources!r}.items():
        file = root / name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(base64.b64decode(encoded))
    sys.path.insert(0, str(root))
    sys.argv = [str(root / "qa/verify_executor_ct101.py"), "--inside"] + {(['--meeting'] if args.meeting else ['--personal'] if args.personal else ['--conversation'] if args.conversation else [])!r}
    runpy.run_path(sys.argv[0], run_name="__main__")
'''
    subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5', 'karen-local',
                    'pct', 'exec', '101', '--', 'python3', '-B', '-'],
                   input=bootstrap.encode('utf-8'), check=True, timeout=520)


if __name__ == '__main__':
    main()
