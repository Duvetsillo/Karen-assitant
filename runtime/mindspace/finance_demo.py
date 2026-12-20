"""Fixed synthetic workflow reused by the local Workspace and its acceptance test."""
from contextlib import closing
from datetime import datetime, timedelta
from decimal import Decimal
import sqlite3
from uuid import UUID, uuid5
from zoneinfo import ZoneInfo

from .projects import ProjectConflict
from .storage import canonical, identifier

OBJECTIVE = 'Comparación mensual de gastos'
AGENTS = ('rebecca', 'aqua', 'karen')
TITLE = ('Conciliar los avisos', 'Comparar los dos meses', 'Preparar el informe')
OUTPUT = ('Totales conciliados', 'Variación del gasto', 'Informe de cobertura sintética')


def plan(project):
    ids = [str(uuid5(UUID(project), agent)) for agent in AGENTS]
    return [{'id': ids[index], 'agent': agent, 'context': TITLE[index], 'expected': OUTPUT[index],
             'depends_on': ids[index - 1:index] if index else [], 'priority': 2, 'seconds': 30}
            for index, agent in enumerate(AGENTS)]


def synthetic_task(project):
    if project['coordinator'] != 'karen' or project.get('meeting') or len(project['tasks']) != len(AGENTS):
        return False
    return all(
        all(task.get(key) == value for key, value in spec.items())
        for task, spec in zip(project['tasks'], plan(project['id']), strict=True)
    )


def project_view(project):
    return {**project, 'synthetic_finance': synthetic_task(project)}


def reconcile(created):
    from cryptography.fernet import Fernet
    from finance_preview import FixtureBank, fixture_ledger

    day = datetime.fromtimestamp(created, ZoneInfo('America/Santo_Domingo')).date()
    months = [(day.replace(day=1) - timedelta(days=1)).isoformat()[:7], day.isoformat()[:7]]
    bank = FixtureBank('avisos@banco.invalid', 'Banco Demo')
    with closing(sqlite3.connect(':memory:')) as db:
        ledger = fixture_ledger(db, Fernet.generate_key())
        notices = [('a', 0, '100.00', 'TX-A1'), ('b', 1, '125.00', 'TX-B1'), ('c', 1, '125.00', 'TX-B1')]
        for source, month, amount, reference in notices:
            body = f'Fecha: {months[month]}-01\nImporte: DOP {amount}\nComercio: Mercado Prueba\nReferencia: {reference}'
            ledger.ingest(bank, {'id': source, 'from': bank.sender, 'subject': 'Consumo de tarjeta', 'body': body})
        return {'months': months,
                'net': [ledger.monthly(month)['totals']['DOP']['net'] for month in months],
                'currency': 'DOP', 'coverage': 'synthetic_partial'}


def run_demo(core, command):
    if set(command) != {'id', 'project', 'action'} or command['action'] not in {'create', 'step'}:
        raise ValueError('Invalid demo request')
    project_id = identifier(command['project'])
    request_id = identifier(command['id'])
    base = {'id': request_id, 'project': project_id}
    if command['action'] == 'create':
        core.apply_project({**base, 'action': 'create', 'actor': 'karen', 'recipient': 'karen',
                            'objective': OBJECTIVE, 'tasks': plan(project_id)})
        return project_view(core.projects.read(project_id))
    project = core.projects.read(project_id)
    if project is None or not synthetic_task(project):
        raise ProjectConflict('Expected a synthetic finance project')
    if any(event['id'] == request_id for event in project['events']):
        return project_view(project)
    tasks = project['tasks']
    for index, task in enumerate(tasks):
        if task['state'] == 'complete':
            continue
        actor = task['agent']
        record = {**base, 'task': task['id'], 'actor': actor, 'recipient': actor}
        core.apply_project({**record, 'action': 'claim'})
        result = reconcile(project['events'][0]['at'])
        if index >= 1:
            previous, current = map(Decimal, result['net'])
            result['delta'] = format(current - previous, '.2f')
        if index == 2:
            result['report'] = (
                f"Informe de prueba con cobertura sintética parcial. "
                f"{result['months'][0]}: DOP {result['net'][0]}. "
                f"{result['months'][1]}: DOP {result['net'][1]}. "
                f"Variación: DOP {result['delta']}."
            )
        core.apply_project({**record, 'id': str(uuid5(UUID(request_id), 'finish')),
                            'action': 'finish', 'claim': request_id, 'result': canonical(result)})
        return project_view(core.projects.read(project_id))
    return project_view(project)
