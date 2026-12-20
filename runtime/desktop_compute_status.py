"""Read the optional Windows compute offer through a local authenticated tunnel."""
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
import json
import time


MAX_STATUS_BYTES = 2048
MAX_TTL_SECONDS = 10
REASONS = {'paused', 'stopped', 'desktop_unavailable', 'gaming_or_fullscreen', 'stream_process_present',
           'user_active', 'job_running', 'video_engine_busy', 'resource_budget', 'ollama_busy', 'telemetry_unavailable'}
METRICS = {'vram_total_mib': 256000, 'vram_free_mib': 256000, 'gpu_percent': 100,
           'ram_total_mib': 4194304, 'ram_free_mib': 4194304}


@dataclass(frozen=True)
class ComputeOffer:
    expires_at: float

    def current(self):
        return time.monotonic() < self.expires_at


def poll_compute_status(port, token):
    """Read a private loopback worker, publishing only bounded telemetry."""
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
    if (type(ttl) is not int or not 1 <= ttl <= MAX_TTL_SECONDS or type(status.get('ready')) is not bool
            or type(status.get('job_running')) is not bool or 'reason' not in status):
        return None
    offer = ComputeOffer(started + ttl)
    if not offer.current():
        return None
    reason = status['reason']
    if reason is not None and (not isinstance(reason, str) or reason not in REASONS):
        reason = 'telemetry_unavailable'
    raw_metrics = status.get('metrics')
    metrics = {key: raw_metrics[key] for key, limit in METRICS.items()
               if type(raw_metrics.get(key)) is int and 0 <= raw_metrics[key] <= limit} if isinstance(raw_metrics, dict) else {}
    signal = raw_metrics.get('fullscreen_signal') if isinstance(raw_metrics, dict) else None
    if signal in ('shell_busy', 'direct3d_fullscreen', 'presentation_mode', 'window_covers_monitor'):
        metrics['fullscreen_signal'] = signal
    return {'offer': offer, 'ready': status['ready'], 'running': status['job_running'],
            'reason': reason, 'metrics': metrics}


def poll_compute_offer(port, token):
    """Return an expiring offer. The worker still admits every individual job."""
    status = poll_compute_status(port, token)
    if status and status['ready'] and not status['running'] and status['reason'] is None:
        return status['offer']
    return None
