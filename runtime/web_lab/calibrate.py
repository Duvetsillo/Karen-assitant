"""Casos etiquetados de documentación real del repositorio. Sin notas privadas."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from server_knowledge import VaultIndex
from .memory import lookup

CASES = [
    ("MemoryStore SQLite", "MEMORY_ENGINE"),
    ("permisos Edge", "BROWSER_HISTORY"),
    ("calendar_event_propose", "CALENDAR_WRITE"),
    ("automatizaciones scheduler", "AUTOMATION"),
    ("FTS5 reconstruible", "MEMORY_ENGINE"),
    ("Edge History", "BROWSER_HISTORY"),
    ("SQLite satélites meteorológicos", None),
    ("Edge horarios metro", None),
    ("scheduler fútbol", None),
    ("iCloud cotización bitcoin", None),
    ("historial NASA Artemis", None),
    ("química orgánica", None),
]
CHECK = [
    ("MemoryStore FTS5", "MEMORY_ENGINE"),
    ("extensión Edge", "BROWSER_HISTORY"),
    ("calendario órbita lunar", None),
    ("SQLite inflación", None),
]


def measure():
    docs = Path(__file__).resolve().parents[1] / "docs"
    with TemporaryDirectory() as directory:
        base = Path(directory)
        vault = base / "docs"
        vault.mkdir()
        for name in sorted({name for _, name in CASES if name}):
            shutil.copyfile(docs / (name + ".md"), vault / (name + ".md"))
        index = VaultIndex(vault, base / "index.db")
        index.refresh()
        for query, expected in CASES + CHECK:
            rows = lookup(index, query)
            score, top = rows[0] if rows else (0, {})
            yield query, expected, score, Path(top.get("path", "")).stem


def calibrate(rows):
    candidates = sorted({score for _, _, score, _ in rows if score > 0})
    def accuracy(threshold):
        return sum((top if score >= threshold else None) == expected
                   for _, expected, score, top in rows)
    return max((accuracy(t), t) for t in candidates)


if __name__ == "__main__":
    rows = list(measure())
    for row in rows:
        print(row)
    print("train", calibrate(rows[:len(CASES)]))
