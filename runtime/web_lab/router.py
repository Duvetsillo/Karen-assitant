"""Un punto de decisión antes del agente. Recibe solo el turno autenticado."""
from dataclasses import dataclass
from datetime import datetime, timedelta
import re
from zoneinfo import ZoneInfo

from .memory import lookup
from .policy import ACTION, QUESTION, TRIGGER, normalize, personal, public_query
from .route import ZONE, answer, local_selector

RD = ZoneInfo(ZONE)
THRESHOLD = 1.0  # web_lab.calibrate, cobertura léxica en un mismo fragmento
WEEKDAYS = "lunes martes miercoles jueves viernes sabado domingo".split()
AGENDA = re.compile(
    r"^(?:dime |muestrame |consulta |revisa |ver )?(?:que tengo(?: agendado| programado)?|"
    r"que hay en (?:mi |la )?(?:agenda|calendario)|(?:mi |la )?(?:agenda|calendario|citas|reuniones|eventos)"
    r"|tengo (?:algo|citas?|reuniones?|eventos?)|que (?:citas|eventos|reuniones) tengo)\b(.*)$")


@dataclass(frozen=True)
class Decision:
    origin: str
    window: tuple | None = None
    query: str | None = None


def agenda_window(phrase, now):
    day = now.astimezone(RD).replace(hour=0, minute=0, second=0, microsecond=0)
    phrase = re.sub(r"^(?:para |de |del |el |la |este |esta |proximo )+", "", phrase.strip())
    length = 1
    if phrase in ("hoy", "manana", "pasado manana"):
        day += timedelta(days=("hoy", "manana", "pasado manana").index(phrase))
    elif phrase in WEEKDAYS:
        day += timedelta(days=(WEEKDAYS.index(phrase) - day.weekday()) % 7)
    elif phrase in ("semana", "proxima semana", "semana que viene"):
        day += timedelta(days=(0 if phrase == "semana" else 7) - day.weekday())
        length = 7
    elif phrase == "fin de semana":
        day += timedelta(days=5 - day.weekday())
        length = 2
    elif re.fullmatch(r"(?:dia )?[0-9]{1,2}", phrase):
        number = int(phrase.split()[-1])
        if number < day.day:
            day = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
        try:
            day = day.replace(day=number)
        except ValueError:
            return None
    else:
        return None
    return day, day + timedelta(days=length)


def decide(message, now, score=None):
    """None como puntuación indica que aún no se consultó la memoria."""
    if now.tzinfo is None:
        raise ValueError("Hora sin zona")
    text = " ".join(normalize(message).strip(" ¿?¡!.").split())
    match = AGENDA.fullmatch(text)
    if match and not text.startswith(("agenda una ", "agenda un ")):
        window = agenda_window(match[1], now)
        return Decision("agenda", window) if window else Decision("aclarar")
    if not text or text.startswith("/") or ACTION.search(text):
        return Decision("agente")
    private = personal(message)
    factual = (QUESTION.search(text) or
               (TRIGGER.search(text) and not text.startswith(("hoy ", "hola ", "gracias "))))
    if not factual and not (private and ("?" in message or text.startswith(("recuerdas", "mis ", "mi ")))):
        return Decision("agente")
    if score is None:
        return Decision("recuperar")
    if score >= THRESHOLD:
        return Decision("memoria")
    if private:
        return Decision("ausente")
    query = public_query(message)
    return Decision("web", query=query) if query else Decision("bloqueada")


def read_agenda(credentials, start, end):
    from server_assistant import agenda_reply, calendar_range, render_agenda
    if end - start == timedelta(days=1):
        return agenda_reply(credentials, "today", now=start)
    return render_agenda(calendar_range(credentials, start, end), start, end)


@dataclass(frozen=True)
class Reply:
    origin: str
    text: str
    sent_query: str | None = None


def dispatch(message, *, now, calendar, index, agent, budget=None, enabled=False,
             web_enabled=False, audit=None, select=local_selector, transport=None):
    """Adaptadores inyectados por el llamador. Desactivado devuelve control al gateway."""
    if enabled is not True:
        return None
    current = now.astimezone(RD)
    stamp = current.isoformat(timespec="minutes") + " " + ZONE

    def reply(origin, body, query=None):
        return Reply(origin, f"{origin} · {stamp}\n{body}", query)

    decision = decide(message, now)
    if decision.origin == "aclarar":
        return reply("agenda", "¿Para qué día quieres consultar el calendario?")
    if decision.origin == "agenda":
        try:
            result = calendar(*decision.window)
            if not isinstance(result, str) or not result.strip():
                raise ValueError("Agenda vacía")
            return reply("agenda", result)
        except Exception:
            return reply("agenda", "No pude leer el calendario.")
    if decision.origin == "agente":
        if agent is None:
            return Reply("agente", stamp)
        try:
            return reply("agente", agent(message, stamp))
        except Exception:
            return reply("agente", "No pude obtener respuesta del agente.")
    try:
        matches = lookup(index, message)
    except Exception:
        return reply("memoria", "No pude consultar tus notas.")
    decision = decide(message, now, matches[0][0] if matches else 0)
    if decision.origin == "memoria":
        citations = [f'«{row["body"][:450]}»\nFuente: {row["path"]} · {row["modified"][:10]}'
                     for score, row in matches[:3] if score >= THRESHOLD]
        return reply("memoria", "\n".join(citations))
    if decision.origin == "ausente":
        return reply("memoria", "No lo encontré en tus notas.")
    if decision.origin == "bloqueada" or web_enabled is not True:
        return reply("web", "No envié ninguna consulta web.")
    options = {} if transport is None else {"transport": transport}
    result = answer(decision.query, stamp, budget, audit=audit, select=select, **options)
    return Reply("web", "web · " + result.text, result.sent_query)
