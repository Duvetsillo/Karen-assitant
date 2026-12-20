"""Operator conversation turns shared by authorized clients."""
import json
import re
import sqlite3
from uuid import UUID, uuid5

from . import personal_plan
from .finance_demo import synthetic_task
from .projects import ProjectConflict, bounded_text
from .storage import identifier

STATES = {'queued': 'pendiente', 'running': 'en curso', 'complete': 'completa',
          'cancelled': 'cancelada', 'interrupted': 'interrumpida', 'exhausted': 'requiere revisión'}


def answer(text, **data):
    return {'text': text, **data}


def project_status(core, match):
    reference = match['ref']
    if reference in {'ultimo', 'ultimo proyecto', 'ultimo trabajo'}:
        rows = core.projects.recent()
        project = core.projects.read(rows[0]['id']) if rows else None
    else:
        project = core.projects.read(identifier(reference))
    if project is None:
        return answer('No encontré ese proyecto.')
    tasks = project['tasks']
    summary = ', '.join(f"{task['agent'].capitalize()}: {STATES[task['state']]}" for task in tasks)
    if match['kind'] == 'resultado' and tasks[-1]['state'] == 'complete':
        summary = tasks[-1]['result']
        if synthetic_task(project):
            saved = json.loads(summary)
            summary = saved['report']
    return answer(summary, project=project['id'])


def handle_turn(core, request):
    if set(request) != {'id', 'text'}:
        raise ValueError('Invalid personal turn')
    turn_id = identifier(request['id'])
    text = request['text']
    bounded_text(text, 800)
    raw = re.sub(r'^\s*karen(?:[,.:]\s*|\s+)', '', text, flags=re.I).strip()
    normalized = personal_plan.normalize(raw)
    state_query = normalized.removeprefix('muestrame el ')
    if state_query in {'estado del equipo', 'estado del ejecutor', 'proyectos pendientes'}:
        return answer(personal_plan.preview(core, state_query)['answer'])
    if normalized in {'que dispositivos estan conectados', 'dispositivos conectados'}:
        devices = [item['name'] for item in core.devices.list() if item['availability'] == 'observed']
        return answer('Dispositivos observados: ' + ', '.join(devices) + '.' if devices
                      else 'No hay dispositivos con una observación vigente.')
    if normalized in {'que estan haciendo las demas', 'muestrame que estan haciendo las demas', 'actividad del equipo'}:
        live = core.snapshot()
        if not live['guardian']['online'] or live['guardian']['stopped']:
            return answer('Guardian está detenido o sin enlace. La actividad no se puede confirmar.')
        active = [f"{job['agent'].capitalize()} en {job['node']}" for job in live['active_jobs'] if job.get('node')]
        return answer('Trabajo confirmado: ' + ', '.join(active) + '.' if active
                      else 'Guardian no muestra trabajos de proyecto activos.')
    if normalized in {'cuanto gaste este mes', 'gastos de este mes'}:
        return answer('Esta conexión todavía no tiene una fuente bancaria autorizada. El informe disponible usa datos sintéticos.')
    if normalized in {'prepara mi computadora', 'enciende mi computadora'}:
        return answer('Esta conexión no tiene autorización para controlar la PC.')
    match = re.fullmatch(r'(?P<kind>estado|resultado)(?: del)? (?P<ref>ultimo(?: proyecto| trabajo)?|[a-f0-9-]{36})',
                         normalized)
    if match:
        return project_status(core, match)
    cancellation = re.fullmatch(r'cancela (?:el )?(?:trabajo|proyecto) ([a-f0-9-]{36})', normalized)
    if cancellation:
        project_id = identifier(cancellation[1])
        project = core.projects.read(project_id)
        if project is None:
            return answer('No encontré ese proyecto.')
        changed = False
        for item in project['tasks']:
            current = core.projects.read(project_id)
            task = next(row for row in current['tasks'] if row['id'] == item['id'])
            if task['state'] in {'queued', 'running', 'interrupted', 'exhausted'}:
                try:
                    changed |= core.apply_project({'id': str(uuid5(UUID(turn_id), task['id'])),
                                                   'action': 'cancel', 'project': project_id, 'task': task['id'],
                                                   'actor': current['coordinator'], 'recipient': task['agent']})
                except ProjectConflict:
                    continue
        return answer('Registré la cancelación de las tareas pendientes.' if changed else
                      'El proyecto ya no tiene tareas pendientes que cancelar.', project=project_id)
    if not re.match(r'^(investiga|analiza)\b', normalized) and not personal_plan.requested_specialist(normalized):
        return {'handled': False}
    if re.fullmatch(r'(investiga|analiza)( (esto|eso|aquello))?', normalized):
        return answer('¿Qué tema quieres que investigue?')
    plan = personal_plan.preview(core, raw)
    project = personal_plan.save(core, {'id': str(uuid5(UUID(turn_id), 'personal-plan')),
                                        'project': turn_id, 'text': raw, 'level': plan['level']})
    if all(task['state'] == 'complete' for task in project['tasks']):
        return answer(project['tasks'][-1]['result'], project=turn_id)
    if all(task['state'] == 'cancelled' for task in project['tasks']):
        return answer('El trabajo fue cancelado.', project=turn_id)
    if any(task['state'] == 'running' for task in project['tasks']):
        return answer('El trabajo sigue en curso.', project=turn_id)
    if core.executor is not None:
        try:
            core.executor.enqueue({'project': turn_id})
        except (ProjectConflict, OSError, sqlite3.Error, StopIteration):
            # The plan is already durable. An unavailable executor never
            # causes the caller to dispatch the same text through a different channel.
            pass
        else:
            return answer('Envié el trabajo al ejecutor. Puedes pedirme el resultado del último trabajo.',
                          project=turn_id, dispatched=True)
    return answer('Guardé el plan. La ejecución aún no está confirmada.',
                  project=turn_id, dispatched=False)
