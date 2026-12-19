"""Puntuación reproducible sobre fragmentos del VaultIndex existente."""
import re
from server_knowledge import STOP, normalized

FILLER = STOP | set(("cual cuales quien cuando donde como explica explicame dime recuerdas "
                     "recuerda decidimos acordamos hablamos acerca hay puedes busca investigame "
                     "investiga noticias hoy actual ayer ultimo ultima tengo funciona funcionan").split())


def terms(text):
    return {word for word in re.findall(r"\w+", normalized(text))
            if len(word) > 2 and word not in FILLER}


def evidence(message, search):
    words = terms(message)
    if not words:
        return []
    rows = search(" ".join(sorted(words)))
    matches = []
    for row in rows:
        if not row.get("path") or not row.get("body") or not row.get("modified"):
            continue
        overlap = words & terms(" ".join(row.get(k, "") for k in ("title", "heading", "body")))
        matches.append((len(overlap) / len(words), row))
    return sorted(matches, key=lambda item: -item[0])


def lookup(index, message):
    if index.last_refresh is None or index.last_error:
        raise OSError("Índice no disponible")
    return evidence(message, index.search)
