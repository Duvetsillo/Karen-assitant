"""Puente de prueba por stdin. Solo datos sintéticos, sin credenciales ni red."""
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from server_knowledge import VaultIndex
from .router import dispatch, read_agenda


def replay(message):
    with TemporaryDirectory() as directory:
        root = Path(directory)
        docs = root / "docs"
        docs.mkdir()
        (docs / "ensayo.md").write_text("Telescopio orbital de prueba", encoding="utf-8")
        index = VaultIndex(docs, root / "index.db")
        index.refresh()
        calendar = Mock()
        calendar.list_events.return_value = []
        with patch.dict(sys.modules, {"icloud_calendar": calendar}):
            return dispatch(message, now=datetime.fromisoformat("2026-12-19T14:00:00-04:00"),
                            calendar=lambda start, end: read_agenda({}, start, end),
                            index=index, agent=None, enabled=True, web_enabled=False)


if __name__ == "__main__":
    print(json.dumps(asdict(replay(json.load(sys.stdin)))))
