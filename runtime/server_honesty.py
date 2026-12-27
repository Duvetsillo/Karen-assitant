"""Keep Karen from claiming actions that no tool performed.

A 4B model answers "la PC está apagada" to "apaga la PC". It gets a reminder of
its real tools, and its reply is checked before anyone reads it.
"""
import re

from server_knowledge import normalized

VERBS = ('pon|ponme|ponle|activa|desactiva|apaga|enciende|prende|llama|llamame|abre|abreme|cierra|cierrame|sube|baja|'
         'reinicia|borra|elimina|limpia|manda|mandale|envia|enviale|descarga|instala|desinstala|actualiza|pide|pideme|'
         'compra|comprame|reserva|unete|metete|meteme|entra|conecta|conectate|desconecta|ejecuta|reproduce|toca|pausa|'
         'silencia|bloquea|desbloquea|cambia|mueve|crea|agenda|agendame|programa|programame|cancela|configura|haz|hazme|'
         'paga|transfiere|publica|graba')
ACTION = re.compile(
    r'^[\s¿¡]*(?:(?:oye|hola|hey|ok)[\s,]+)?(?:karen[\s,.:]+)?(?:por favor[\s,]+)?'
    r'(?:(?:me )?(?:puedes|podrias) |quiero que |necesito que |ahora |y )?(?:me |le |lo |la )?'
    rf'(?:{VERBS}|(?:poner|activar|apagar|encender|prender|llamar|abrir|cerrar|subir|bajar|reiniciar|borrar|eliminar|mandar|'
    r'enviar|descargar|instalar|pedir|comprar|reservar|conectar|reproducir|pausar|silenciar|crear|agendar|programar|'
    r'cancelar)(?:me|le|lo|la)?)\b')
# "Haz un resumen" or "ponme un ejemplo" is answered with words, not with an action.
WORDS_ONLY = re.compile(r'\b(?:resumen|lista|ejemplo|idea|plan|chiste|cuento|poema|tabla|rutina|receta|texto|frase|'
                        r'explicacion|comparacion|calculo|traduccion|codigo|script|tema|pregunta)s?\b')
TOOL_WORK = re.compile(r'\b(?:cita|evento|calendario|reunion|agenda|agendame|agendar|recordatorio|nota|notas|recuerdo|borrador)s?\b')
MAIL = re.compile(r'\b(?:correo|email|mail)s?\b')
DESTROY = re.compile(r'\b(?:borra|elimina|limpia|borrar|eliminar|mueve)\b')
DONE = re.compile(
    r'\b(?:he|hemos|esta|estan|queda|quedan|quedo|fue|fueron|ha sido|han sido)\s+(?:ya\s+|ahora\s+|completamente\s+)?'
    r'(?:\w+(?:ad|id)[oa]s?|activ[oa]s?|hech[oa]s?|puest[oa]s?|abiert[oa]s?|list[oa]s?|en marcha|en camino|en curso|sonando)\b|'
    r'\b(?:voy a|procedo a|procedere a|estoy)\s+(?:proceder|\w+(?:ar|er|ir|ando|iendo))(?:lo|la|le|los|las)?\b|'
    r'\b(?:apague|encendi|prendi|active|abri|cerre|llame|envie|mande|borre|elimine|puse|reinicie|pedi|descargue|programe|'
    r'cree|agende|cancele|subi|baje|configure|ejecute|reproduje|pause)\b|'
    r'^(?:listo|hecho|entendido|perfecto|claro|de acuerdo|enseguida|ahora mismo)\b')
DENIAL = re.compile(r"\b(?:no|nunca|tampoco|ningun|ninguna|sin|imposible)\b")
CONDITION = re.compile(r'\b(?:si|cuando|para que|necesitas|puedes|deberias|dime|quieres|quisieras)\b|\?')
EFFECTS = {'memory_note', 'mail_draft', 'calendar_event_propose', 'obsidian_note_propose'}

LIMITS = (
    '[Dayver pide una acción. Lo único que puedes hacer es: consultar su memoria, notas, calendario y correo; proponer un '
    'evento o una nota; guardar un recuerdo, y preparar un borrador de correo. NO controlas la PC, el teléfono, las luces, '
    'la música, WhatsApp, Discord, compras ni servidores, y no tienes modos que activar. Encender o apagar la PC solo funciona si él escribe por WhatsApp «enciende la PC» o «apaga la PC», tal cual. Si pide algo fuera de esa lista, '
    'responde en una sola frase que no puedes hacerlo. No digas que ya está, que lo harás ni que preparaste algo, y no ofrezcas borradores ni otras acciones.]')


def action_request(text):
    """Return whether this asks for something to be done, not told."""
    text = normalized(text).strip()
    return bool(len(text) <= 400 and ACTION.match(text) and not WORDS_ONLY.search(text))


def needs_limits(text):
    """Return whether the action is outside every tool Karen has."""
    plain = normalized(text)
    if not action_request(text) or TOOL_WORK.search(plain):
        return False
    return not MAIL.search(plain) or bool(DESTROY.search(plain))


def claims_action(reply):
    """Return whether any sentence states that the action happened or will."""
    for sentence in re.split(r'(?<=[.!?:;])\s+|\n+', normalized(reply)):
        sentence = sentence.strip(' *-¡¿')
        found = DONE.search(sentence)
        if found and not DENIAL.search(sentence[:found.end()]) and not CONDITION.search(sentence):
            return True
    return False


def honest_reply(asked, reply, tools_used=()):
    """Return a true replacement, or None when the reply can stay as written."""
    if not asked or not reply or not action_request(asked) or EFFECTS & set(tools_used) or not claims_action(reply):
        return None
    plain = normalized(asked)
    if TOOL_WORK.search(plain):
        return 'Todavía no está hecho: no llegué a prepararlo. Pídemelo otra vez con todos los datos.'
    if re.search(r'\b(?:spotify|musica|cancion|volumen)\b', plain):
        return 'No lo hice: desde aquí no controlo la música. En la PC, dile al pet «abre Spotify» o «pausa la música».'
    if re.search(r'\b(?:pc|computadora|compu|ordenador)\b', plain) and re.search(r'\b(?:apag|enc[ie]|prend)', plain):
        return 'No lo hice. Para eso escríbeme por WhatsApp, tal cual: «enciende la PC» o «apaga la PC».'
    return 'No lo hice: desde aquí no puedo hacer eso.'
