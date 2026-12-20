"""Read the optional Windows compute offer through a local authenticated tunnel."""
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
import json
import time


MAX_STATUS_BYTES = 2048
MAX_TTL_SECONDS = 10


@dataclass(frozen=True)
class ComputeOffer:
    expires_at: float

    def current(self):
        return time.monotonic() < self.expires_at


def poll_compute_offer(port, token):
    """Return an expiring offer. The worker still admits every individual job."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("invalid_compute_port")
    if not isinstance(token, str) or not 32 <= len(token) <= 256 or (
        not token.isascii() or any(not 33 <= ord(character) <= 126 for character in token)
    ):
        raise ValueError("invalid_compute_credential")

    started = time.monotonic()
    connection = HTTPConnection("127.0.0.1", port, timeout=2.5)
    try:
        connection.request("GET", "/v1/status", headers={"Authorization": "Bearer " + token})
        with connection.getresponse() as response:
            if response.status != 200:
                return None
            raw = response.read(MAX_STATUS_BYTES + 1)
        if len(raw) > MAX_STATUS_BYTES:
            return None
        status = json.loads(raw)
    except (OSError, ValueError, HTTPException):
        return None
    finally:
        connection.close()

    if not isinstance(status, dict) or type(status.get("version")) is not int or status["version"] != 1:
        return None
    ttl = status.get("ttl_seconds")
    if (type(ttl) is not int or not 1 <= ttl <= MAX_TTL_SECONDS
            or status.get("ready") is not True or status.get("job_running") is not False
            or "reason" not in status or status["reason"] is not None):
        return None
    offer = ComputeOffer(started + ttl)
    return offer if offer.current() else None
