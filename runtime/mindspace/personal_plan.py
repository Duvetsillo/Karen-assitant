"""Preview a finite collaboration plan. Only an operator confirmation can save it."""
import re
import unicodedata
from uuid import UUID, uuid5

from .meetings import create_meeting
from .projects import ProjectConflict, bounded_text
from .storage import identifier


def normalize(text):
    return ''.join(char for char in unicodedata.normalize('NFKD', text.casefold())
                   if not unicodedata.combining(char)).strip(' ¿?¡!.')


def requested_specialist(normalized):
    match = re.match(r'^(?:(?:dile|pidele|delega) a |(?:dile|pidele) (?=(?:aqua|agua|rebecca|rebeca) que\b))'
                     r'(aqua|agua|rebecca|rebeca)\b', normalized)
    if match:
        return 'aqua' if match[1] in {'aqua', 'agua'} else 'rebecca'


def preview(core, text):
    bounded_text(text, 800)
    normalized = normalize(text)
    if normalized in {'estado del equipo', 'estado del ejecutor', 'proyectos pendientes'}:
        counts = core.projects.counts()
        executor = core.snapshot()['execution']
        availability = 'sin ejecutor activo'
        if executor and executor['online'] and not executor['revoked']:
            availability = 'ejecutor en ' + executor['node']
        return {'level': 0, 'agents': [], 'reason': 'Lectura determinista',
                'answer': f"{counts['projects']} proyectos, {counts['pending']} tareas pendientes. {availability.capitalize()}."}
    if re.match(r'^(lee|consulta|muestra|revisa)\s+(mi|mis|la|los)\s+(correo|correos|agenda|calendario|saldo)\b', normalized):
        return {'level': 0, 'agents': [], 'reason': 'Consulta con permiso de fuente',
                'answer': 'La Sala de trabajo no tiene acceso a esa fuente personal. Usa el canal que tiene su permiso.'}

    requested = requested_specialist(normalized)
    specialist = 'rebecca' if re.search(r'\b(concilia|organiza|documenta|finanzas)\b', normalized) else 'aqua'
    if re.match(r'^(convoca|prepara|organiza|quiero)\s+((una|la)\s+)?reunion\b', normalized):
        level, agents, reason = 4, ['rebecca', 'aqua', 'karen'], 'Reunión solicitada explícitamente'
    elif requested:
        level, agents, reason = 2, [requested, 'karen'], 'Delegación expresa y síntesis'
    elif (re.search(r'\b(investiga|investigacion|analiza)\b', normalized)
          and re.search(r'\b(compara|documenta|informe|sintetiza|contrasta)\b', normalized)):
        level, agents, reason = 3, ['aqua', 'rebecca', 'karen'], 'Investigación con un entregable adicional'
    elif re.search(r'\b(segunda opinion|delega|consulta a aqua|consulta a rebecca|verifica con|posible contradiccion)\b', normalized):
        if 'a rebecca' in normalized:
            specialist = 'rebecca'
        level, agents, reason = 2, [specialist, 'karen'], 'Delegación y síntesis'
    else:
        level, agents, reason = 1, ['karen'], 'Una respuesta acotada'
    return {'level': level, 'agents': agents, 'reason': reason}


def save(core, request):
    if set(request) != {'id', 'project', 'text', 'level'} or type(request['level']) is not int:
        raise ValueError('Invalid plan confirmation')
    project = identifier(request['project'])
    operation = identifier(request['id'])
    text = request['text']
    plan = preview(core, text)
    if request['level'] != plan['level'] or plan['level'] == 0:
        raise ProjectConflict('The confirmed plan changed or does not require a project')
    if plan['level'] == 4:
        # The full objective is retained. The agenda is fixed and concise.
        return create_meeting(core, {'id': operation, 'project': project, 'objective': text,
                                     'participants': plan['agents'], 'seconds': 240,
                                     'agenda': ['Revisar la cuestión planteada.', 'Proponer una decisión y el siguiente paso.']})
    tasks = []
    for agent in plan['agents']:
        delivery = {'aqua': 'Hallazgo técnico verificable', 'rebecca': 'Evidencia ordenada y límites',
                    'karen': 'Respuesta breve con conclusión y límites'}[agent]
        tasks.append({'id': str(uuid5(UUID(project), agent)), 'agent': agent,
                      'context': delivery, 'expected': 'Una respuesta de hasta 45 palabras',
                      'depends_on': [tasks[-1]['id']] if tasks else [], 'priority': 2, 'seconds': 90})
    core.apply_project({'id': operation, 'project': project, 'action': 'create', 'actor': 'karen',
                        'recipient': 'karen', 'objective': text, 'tasks': tasks})
    return core.projects.read(project)
