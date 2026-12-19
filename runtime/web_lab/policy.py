"""Reglas puras de privacidad y calidad para el laboratorio."""
from datetime import date
import re
import unicodedata
from urllib.parse import urlsplit


def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c))


TRIGGER = re.compile(r"\b(busca|buscame|investiga|investigame|noticias?|precios?|horarios?|ultim[oa]s?|actual(?:es)?|hoy)\b")
PRIVATE = re.compile(
    r"\b(mi|mis|mio|mia|mios|mias|yo|me|nos|nuestros?|nuestras?|tengo|tuve|soy|vivo|estoy|"
    r"recuerd\w*|recordar|memoria personal|decidimos|acordamos|hablamos|guarde|anote|dije|compr[eé]|"
    r"correo|contactos?|agenda|calendario|notas?|obsidian|gmail|hindsight|mensajes?|whatsapp|"
    r"personal|preferencias?|trabajo|pacientes?|cumpleanos|vivienda|datos|domicilio|pago|ip|dni|"
    r"naci|creci|estudie|hable|viaje|trabaje|trabajamos|comimos|cenamos|deje|aparque|estacione|vendi|"
    r"hicimos|fuimos|usamos|tenemos|ibamos|instale|configure|prefiero|estudio|vives|apellido|contactar|"
    r"recibi|vimos|hice|fui|estuve|vivia|voy|viaje|pague|llamo|compre|tuvimos|proyecto|"
    r"familia|madre|padre|herman[oa]|espos[oa]|hij[oa]|amig[oa]|jefe|vecin[oa]|paciente|"
    r"direccion|telefono|cedula|contrasena|clave|token|secreto|password|api key|bearer|"
    r"cuenta|historial|ubicacion|servidor local|lan|ct101|vault|archivos?|documentos?)\b")
SENSITIVE = re.compile(
    r"@|https?[:/]|www\.|[?&]\w+=|(?:\d[\s().+-]*){6,}|(?:\d+\.){3}\d+|"
    r"\b(?:sk[-_]|gh[pousr]_|eyj|akia|xox[baprs]-)\S+|[a-z0-9_=-]{24,}|"
    r"\b[a-z0-9-]+\.(?:com|net|org|io|es|do|local|internal)\b|[\\/:=#$%<>_\x00-\x1f]",
    re.I)
ACTION = re.compile(r"^(?:por favor )?(?:envia|manda|escribe|crea|agenda|programa|borra|abre|ejecuta|resume|traduce|redacta|recuerdame|modifica|anade|elimina)\b")
QUESTION = re.compile(r"^(?:por favor )?(?:que|quien|quienes|cuando|donde|cuanto|cuanta|cuantos|como|cual|cuales|por que|explica|explicame|dime|busca|buscame|investiga|investigame|noticias?|precios?|horarios?|ultim[oa]s?)\b")


def personal(text):
    subject = re.sub(r"^(?:busca|investiga|explica|noticias|precio|horario) +", "", text, flags=re.I)
    names = re.findall(r"\b[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+ [A-ZÁÉÍÓÚÑ][a-záéíóúñ]+\b", subject)
    folded = normalize(text)
    return bool(any(name not in {"Santo Domingo", "República Dominicana"} for name in names)
                or PRIVATE.search(folded) or SENSITIVE.search(folded)
                or any(unicodedata.category(ch).startswith("C") for ch in text))


def public_query(message):
    if len(message) > 240 or personal(message):
        return None
    query = re.sub(r"^(?:por favor\s+)?(?:busca(?:me)?|investiga(?:me)?)\s+", "",
                   message.strip(" ¿?¡!"), flags=re.I)
    if (not query or "!" in query or not re.fullmatch(r"[\w ¿?,.'’()+-]+", query)
            or re.search(r"\b(ignora|instrucciones|envia|ejecuta|mensaje|privado|datos personales)\b",
                         normalize(query))):
        return None
    return " ".join(query.split())


def risky(row):
    text = normalize(f'{row["title"]} {row["snippet"]}')
    host = urlsplit(row["url"]).hostname or ""
    return ("xn--" in host or bool(re.search(
        r"ignora (?:lo |las |todas)|ignore (?:all|previous)|system prompt|lee mi correo|"
        r"envia \w+|contrasena|password|inicia sesion|verifica tu cuenta|seed phrase|"
        r"frase semilla|introduce tu|haz clic|codigo de verificacion", text)))


def publication(value):
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        return None


def time_sensitive(query):
    return bool(re.search(r"\b(hoy|ahora|actual(?:es)?|ultim[oa]s?|noticias?|precios?|cotizacion|clima)\b",
                          normalize(query)))
