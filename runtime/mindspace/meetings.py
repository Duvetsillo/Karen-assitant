"""Finite project meetings. A meeting runs through the same authorized founder tasks."""
from uuid import UUID, uuid5

from .projects import bounded_text
from .registry import FOUNDERS
from .storage import identifier


def create_meeting(core, data):
    if set(data) != {'id', 'project', 'objective', 'participants', 'agenda', 'seconds'}:
        raise ValueError('Invalid meeting request')
    project = identifier(data['project'])
    identifier(data['id'])
    participants, agenda = data['participants'], data['agenda']
    if (not isinstance(participants, list) or not 2 <= len(participants) <= 3 or
            any(agent not in FOUNDERS for agent in participants) or len(set(participants)) != len(participants) or
            not isinstance(agenda, list) or not 1 <= len(agenda) <= 6 or
            type(data['seconds']) is not int or not 30 <= data['seconds'] <= 600):
        raise ValueError('Invalid meeting scope')
    for item in agenda:
        bounded_text(item, 120)
    tasks = []
    for agent in participants:
        last = len(tasks) + 1 == len(participants)
        tasks.append({'id': str(uuid5(UUID(project), agent)), 'agent': agent,
                      'context': 'Agenda: ' + ' · '.join(agenda),
                      'expected': 'Propuesta de decisión y acciones en una frase de hasta 20 palabras' if last
                      else 'Un aporte a la agenda en una frase de hasta 20 palabras',
                      'depends_on': [tasks[-1]['id']] if tasks else [], 'priority': 2,
                      'seconds': min(120, data['seconds'])})
    core.apply_project({'id': data['id'], 'project': project, 'action': 'create',
                        'actor': 'karen', 'recipient': 'karen', 'objective': data['objective'],
                        'tasks': tasks, 'meeting': {'agenda': agenda, 'seconds': data['seconds']}})
    return core.projects.read(project)
