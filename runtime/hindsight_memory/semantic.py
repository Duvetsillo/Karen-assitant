"""Optional meaning-based recall for chat turns. An outage never blocks a reply."""
import http.client
import json
import os
from pathlib import Path
import ssl
import threading
import time
import urllib.request

from .guard import checked_text

URL = 'https://192.168.100.115:19443/memory/obsidian/recall'


class SemanticNotes:
    def __init__(self, key, ca, timeout=1.5, cooldown=60):
        self.key = Path(key).read_text().strip()
        if len(self.key) < 32:
            raise ValueError('Missing memory credential')
        self.context = ssl.create_default_context(cafile=str(ca))
        self.timeout, self.cooldown = timeout, cooldown
        self.retry_at = 0
        self.slot = threading.Lock()

    @classmethod
    def from_credentials(cls):
        """Use the credentials that systemd grants to the service, if any."""
        root = Path(os.environ.get('CREDENTIALS_DIRECTORY', '/nonexistent'))
        try:
            return cls(root / 'hindsight_key', root / 'hindsight_ca')
        except (OSError, ValueError):
            return None

    def fetch(self, query):
        request = urllib.request.Request(URL, data=json.dumps({'query': query}).encode(), headers={
            'Content-Type': 'application/json', 'Authorization': 'Bearer ' + self.key})
        with urllib.request.urlopen(request, context=self.context, timeout=self.timeout) as response:
            return json.loads(response.read(1024 * 1024))

    def recall(self, query):
        """Return [{path, digest, body, score}] ordered by similarity."""
        if time.monotonic() < self.retry_at or not self.slot.acquire(blocking=False):
            return []
        try:
            results = self.fetch(checked_text(query, 800))['results']
            rows = [{'path': row['metadata']['path'], 'digest': row['metadata']['source_sha256'],
                     'body': row['text'], 'score': (row.get('scores') or {}).get('semantic') or 0}
                    for row in results]
            return sorted(rows, key=lambda row: -row['score'])
        except (OSError, http.client.HTTPException):
            self.retry_at = time.monotonic() + self.cooldown
            return []
        except (ValueError, KeyError, TypeError, AttributeError):
            return []
        finally:
            self.slot.release()
