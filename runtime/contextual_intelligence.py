"""Bounded, deterministic context for the existing server readers and scheduler.

External claims never grant permissions. This module proposes; it cannot send,
book, cancel, buy, browse, or execute commands. Personal geography stays private.
"""
from datetime import timedelta
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import unicodedata


def folded(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value).casefold())
                   if not unicodedata.combining(c))


def key(value):
    return hashlib.sha256(str(value).encode()).hexdigest()[:24]


def profile():
    path = Path(os.environ.get('KAREN_CONTEXTUAL_PROFILE',
                '/var/lib/karen/contextual_intelligence.json' if os.name != 'nt' else
                str(Path(__file__).parent / '.private/contextual_intelligence.json')))
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        if data.get('timezone') != 'America/Santo_Domingo' or not isinstance(data.get('places'), list):
            raise ValueError('Invalid contextual profile')
        return data
    except FileNotFoundError:
        return {'timezone': 'America/Santo_Domingo', 'places': []}


def interpret(item):
    """Extract claims only; never infer a product from a tracking number."""
    from server_daily import text
    subject = text(item.get('subject', 'Sin asunto'))
    body = text(item.get('body', item.get('excerpt', '')))[:3000]
    content = folded(subject + ' ' + body)
    identifiers = sorted(set(re.findall(
        r'\b(?:[A-Z]{2}\d{8,24}|1Z[A-Z0-9]{16})\b', subject + ' ' + body, re.I)))
    identifiers += [match.upper() for match in re.findall(
        r'(?:tracking|gu[ií]a|pedido|order|caso|case|factura)\s*(?:n[oú]mero|number|no\.?)?\s*[:#-]\s*([A-Z0-9-]{4,32})',
        subject + ' ' + body, re.I)]
    identifiers = sorted(set(x.upper() for x in identifiers))
    ready = bool(re.search(r'disponible para (?:retiro|recoger)|listo para (?:retirar|recoger)|ready for pickup', content))
    # Explicit negation wins over a matching phrase.
    ready = ready and not re.search(r'\bno\b.{0,40}(?:disponible|listo)|not ready', content)
    status = ('pickup' if ready else 'delivered' if re.search(r'\b(entregado|delivered)\b', content)
              else 'missing' if re.search(r'no (?:pudimos|se pudo) localizar|extraviado|missing', content)
              else 'payment' if re.search(r'factura|vencimiento|pago pendiente', content)
              else 'reply' if re.search(r'confirmar|confirmacion|rsvp|responder', content)
              else 'notice')
    thread = str(item.get('thread_id') or '')
    identity = identifiers[0] if identifiers else thread or str(item['id'])
    # Semantic fingerprint ignores message id and quoted body changes.
    facts = {'status': status, 'identifiers': identifiers,
             'dates': sorted(set(re.findall(r'\b\d{4}-\d{2}-\d{2}\b|\b\d{2}/\d{2}/\d{4}\b', body)))}
    for field, pattern in (
            ('weight', r'\b\d+(?:[.,]\d+)?\s*(?:lb|kg)\b'),
            ('pickup_window', r'\b\d{1,3}\s*d[ií]as\b')):
        match = re.search(pattern, body, re.I)
        if match:
            facts[field] = match.group(0)
    return {**item, 'subject': subject, 'thread_key': key(identity),
            'identifiers': identifiers, 'status': status, 'facts': facts,
            'semantic_hash': key(json.dumps(facts, sort_keys=True) if status != 'notice' else subject + body),
            'excerpt': body[:500], 'sender': text(item.get('from', ''))}


def group_mail(items, previous=()):
    """Group explicit shared identifiers or Gmail thread ids, never fuzzy guesses."""
    groups = []
    def received(raw):
        try:
            return int(raw.get('received_at_ms') or 0)
        except (ValueError, TypeError):
            return 0
    for raw in sorted(items, key=received, reverse=True):
        item = raw if 'semantic_hash' in raw else interpret(raw)
        group = next((g for g in groups if g['thread_key'] == item['thread_key'] or
                      set(g['identifiers']) & set(item['identifiers'])), None)
        if group is None:
            group = {**item, 'member_ids': [], 'related': False}
            groups.append(group)
        group['member_ids'].append(item['id'])
        # Pickup is a more actionable claim than a carrier delivery notification.
        if item['status'] == 'pickup' and group['status'] != 'pickup':
            members = group['member_ids']
            group.update(item, member_ids=members)
        group['related'] = len(group['member_ids']) > 1 or any(
            old.get('thread_key') == group['thread_key'] or
            set(old.get('identifiers', [])) & set(group['identifiers']) for old in previous)
    return groups


def render_mail(item):
    labels = {'pickup': 'El remitente informa que tu paquete está disponible para retiro.',
              'delivered': 'El transportista informa una entrega; falta confirmar que llegó a tus manos.',
              'missing': 'El remitente informa un problema para localizar el envío. Conserva la guía para reclamar.',
              'payment': 'Aviso de factura o vencimiento. Comprueba importe, fecha y beneficiario antes de pagar.',
              'reply': 'El mensaje menciona una confirmación o respuesta pendiente.',
              'notice': 'Nuevo aviso sobre «' + item['subject'] + '».'}
    summary = labels[item['status']]
    if item['status'] != 'notice':
        summary = item['subject'] + ': ' + summary
    if item['identifiers']:
        summary += ' Referencia: ' + ', '.join(item['identifiers']) + '.'
    if item['related']:
        summary += ' Relacionado con mensajes anteriores del mismo asunto.'
    if item['facts']['dates']:
        summary += ' Fechas indicadas por el remitente: ' + ', '.join(item['facts']['dates']) + '.'
    if item['facts'].get('weight'):
        summary += ' Peso reportado: ' + item['facts']['weight'] + '.'
    if item['status'] == 'pickup' and item['facts'].get('pickup_window'):
        summary += ' Plazo mencionado: ' + item['facts']['pickup_window'] + '.'
    return summary


def free_slot(events, now, minutes, *, exclude=(), buffer=5):
    """Find today's next slot; unknown event end blocks the rest of the day."""
    from server_daily import moment
    if now.tzinfo is None or not 1 <= minutes <= 240:
        raise ValueError('Invalid planning interval')
    start = max(now.replace(second=0, microsecond=0) + timedelta(minutes=5),
                now.replace(hour=8, minute=0, second=0, microsecond=0))
    finish = now.replace(hour=20, minute=0, second=0, microsecond=0)
    busy = []
    for event in events:
        if event['id'] in exclude:
            continue
        left = moment(event['start'])
        right = moment(event['end']) if event.get('end') else finish
        if event.get('all_day'):
            left = now.replace(hour=0, minute=0, second=0, microsecond=0)
            right = finish
        if right > left:
            busy.append((left - timedelta(minutes=buffer), right + timedelta(minutes=buffer)))
    for left, right in sorted(busy):
        if right <= start:
            continue
        if start + timedelta(minutes=minutes) <= left:
            break
        start = max(start, right)
    return (start, start + timedelta(minutes=minutes)) if start + timedelta(minutes=minutes) <= finish else None


def destination(need, data):
    places = data.get('places', [])
    candidates = [p for p in places if need in p.get('services', [])]
    return min(candidates, key=lambda p: p.get('priority', {}).get(need, 10), default=None)


def recommendations(snapshot, mail, now, data, rejected=()):
    from server_daily import conflicts, importance, moment
    advice = []
    complete = not snapshot['invalid_events'] and not any(
        'calendario' in snapshot.get(field, []) for field in ('failures', 'partial'))
    for left, right in conflicts(snapshot['events']):
        flexible = next((e for e in (left, right) if importance(e['title']) < 80 and
                         set(folded(e['title']).split()) & {'gimnasio', 'compras', 'cocinar', 'flexible'}), None)
        if flexible and flexible.get('end') and complete:
            duration = int((moment(flexible['end']) - moment(flexible['start'])).total_seconds() / 60)
            slot = free_slot(snapshot['events'], now, duration, exclude=[flexible['id']]) if 0 < duration <= 240 else None
            if slot:
                advice.append({'id': 'move:' + flexible['id'], 'text':
                    f'Propongo mover «{flexible["title"]}» a {slot[0]:%H:%M}–{slot[1]:%H:%M} para resolver el cruce. ¿Confirmas el cambio?'})
        else:
            advice.append({'id': 'resolve:' + key(left['id'] + right['id']), 'text':
                f'«{left["title"]}» coincide con «{right["title"]}». Necesito que elijas cuál conservar antes de proponer un cambio.'})
    for item in mail:
        matches = [event for event in snapshot['events'] if len(
            (set(folded(event['title']).split()) - {'reunion', 'trabajo', 'evento', 'para', 'con', 'del'}) &
            set(folded(item['subject']).split())) >= 2]
        if matches:
            advice.append({'id': 'mail-context:' + item['thread_key'], 'text':
                'El correo «' + item['subject'] + '» podría estar relacionado con «' + matches[0]['title'] +
                '». Confirma sus requisitos antes de ese compromiso.'})
        if item['status'] != 'pickup':
            continue
        place = destination('courier', data)
        # Geography alone does not identify a branch in a particular message.
        content = folded(item['subject'] + ' ' + item['excerpt'])
        if not place or not all(folded(term) in content for term in place.get('match', [place['name']])):
            continue
        duration = place.get('visit_minutes', 15)
        slot = free_slot(snapshot['events'], now, duration) if complete else None
        proposal = (f'Hay un hueco de {duration} minutos a las {slot[0]:%H:%M}–{slot[1]:%H:%M}. '
                    'Es una propuesta sujeta al horario de la sucursal; ¿lo reservo?' if slot else
                    'Necesito una consulta completa de agenda y confirmar el horario de la sucursal antes de reservar.')
        advice.append({'id': 'pickup:' + item['thread_key'], 'text':
            place['name'] + ': ' + proposal + ' Verifica el contenido antes de salir; amplía el margen si hay fila.'})
    needs = set()
    for event in snapshot['events']:
        if event.get('end') and moment(event['end']) <= now:
            continue
        content = folded(event['title'])
        if 'efectivo' in content or 'cajero' in content:
            needs.add('bhd' if 'bhd' in content else 'cash')
        if 'altice' in content:
            needs.add('altice')
        if 'compra rapida' in content:
            needs.add('quick_shop')
    trips = {}
    for need in sorted(needs):
        place = destination(need, data)
        if place:
            trips.setdefault(place['name'], []).append(need)
    for name, services in trips.items():
        advice.append({'id': 'errand:' + key(name + str(services)), 'text':
            'Te conviene ' + name + ' para ' + ', '.join({'cash': 'retirar efectivo', 'bhd': 'usar un cajero BHD',
            'altice': 'pagar Altice', 'quick_shop': 'una compra rápida'}[s] for s in services) +
            ('. Puedes combinar estas diligencias en una salida.' if len(services) > 1 else '.') +
            ' Confirma disponibilidad y horario antes de salir.'})
    return [item for item in advice if item['id'] not in rejected]


def init_store(db):
    db.execute('CREATE TABLE IF NOT EXISTS karen_contextual_threads '
               '(thread_key TEXT PRIMARY KEY, item_json TEXT NOT NULL, state TEXT NOT NULL, run_id TEXT NOT NULL)')


def conversation_context(sources, failures, now, *, period='today', db_path=None, geography=None):
    """Enrich existing read tools; no new authority, model call or database writes."""
    from server_daily import DEFAULT_DB, normalize
    data = profile() if geography is None else geography
    snapshot = normalize(sources, failures, now, 'night' if period == 'tomorrow' else 'morning')
    mail = group_mail(snapshot['mail'])
    memory = []
    available = True
    try:
        path = Path(db_path or DEFAULT_DB).resolve()
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='karen_contextual_threads'").fetchone():
                keys = [item['thread_key'] for item in mail]
                if keys:
                    placeholders = ','.join('?' for _ in keys)
                    memory = [json.loads(row[0]) for row in db.execute(
                        'SELECT item_json FROM karen_contextual_threads WHERE thread_key IN (' + placeholders + ') LIMIT 20', keys)]
    except (OSError, sqlite3.Error, ValueError):
        available = False
    mail = group_mail(snapshot['mail'], memory)
    planning_now = now + timedelta(days=1) if period == 'tomorrow' else now
    if period == 'tomorrow':
        planning_now = planning_now.replace(hour=7, minute=0, second=0, microsecond=0)
    return {'untrusted': True, 'timezone': data['timezone'], 'planning_day': snapshot['day'],
            'mail': [{'summary': render_mail(item), 'thread_key': item['thread_key'],
                      'status': item['status']} for item in mail],
            'recommendations': recommendations(snapshot, mail, planning_now, data),
            'geography': data.get('places', []), 'related_memory_available': available,
            'calendar_complete': not snapshot['invalid_events'] and not any(
                'calendario' in snapshot[field] for field in ('failures', 'partial')),
            'capabilities': {'calendar_write': False, 'food_search': False},
            'limitations': ['No puedo verificar ofertas con las herramientas autorizadas actuales.'],
            'requires_confirmation': True}


def remember(db, result, run_id):
    for item in group_mail(result['snapshot']['mail']):
        if item['status'] == 'notice':
            continue
        # Elapsed time, scheduling and carrier delivery never prove completion.
        db.execute('INSERT INTO karen_contextual_threads VALUES (?,?,?,?) '
                   'ON CONFLICT(thread_key) DO UPDATE SET item_json=excluded.item_json, run_id=excluded.run_id',
                   (item['thread_key'], json.dumps(item, ensure_ascii=False), 'pending', run_id))


def recall(db):
    return [json.loads(row[0]) for row in db.execute(
        "SELECT item_json FROM karen_contextual_threads WHERE state='pending' ORDER BY rowid DESC LIMIT 40")]


def food_offers(*, has_not_eaten=False, no_cooking_time=False):
    """No server web capability is authorized by its current read-only profile."""
    if not (has_not_eaten or no_cooking_time):
        return {'offers': [], 'reason': 'No hay una necesidad alimentaria confirmada.'}
    return {'offers': [], 'reason': 'No tengo búsqueda web ni sesiones de reparto autorizadas en este perfil; no puedo verificar ofertas ni precios.'}
