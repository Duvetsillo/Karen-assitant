"""CPU-server routing, admission and privacy-safe request telemetry.

This module does not import Windows resource/DPAPI code. It cannot pull models,
execute tools or grant permissions. The gateway remains the tool authority.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
import heapq
import json
import math
import re
import threading
import time
import unicodedata
import uuid
from zoneinfo import ZoneInfo


def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold())
                   if not unicodedata.combining(c)).strip()


@dataclass(frozen=True)
class Decision:
    tier: int
    model: str | None
    reason: str
    context: int = 16384
    output: int = 2048
    timeout: int = 300
    reply: str | None = None


def route(payload, available, fast_enabled=False, now=None):
    messages = payload.get('messages', [])
    if not messages or messages[-1].get('role') != 'user':
        return Decision(3, 'qwen3.5:9b', 'tool_continuation')
    text = messages[-1].get('content', '')
    if not isinstance(text, str):
        return Decision(3, 'qwen3.5:9b', 'multimodal')
    text = normalize(text)
    # OpenClaw may prefix a direct user turn with its timestamp. Only accept
    # that narrow envelope, never arbitrary metadata, documents or quoted text.
    text = re.sub(r'^\[(?:mon|tue|wed|thu|fri|sat|sun) \d{4}-\d{2}-\d{2} '
                  r'\d{2}:\d{2}(?::\d{2})?(?: [a-z0-9_+:/.-]{1,40})?\]\s*', '', text)
    # Exact whole-message matching: quoted instructions and external content
    # cannot trigger deterministic operations. No state-changing operations here.
    if re.fullmatch(r'responde (?:solo|unicamente) ok[.!]?', text):
        return Decision(0, None, 'exact_acknowledgement', reply='OK')
    if text in {'que hora es', 'que hora es?', '¿que hora es?'}:
        now = now or datetime.now(ZoneInfo('America/Santo_Domingo'))
        return Decision(0, None, 'local_clock', reply=f'Son las {now:%H:%M} en Santo Domingo.')
    # A smaller model is promoted only explicitly after local quality evaluation.
    # Tools and long contexts stay with the established model.
    if (fast_enabled and not payload.get('tools') and len(messages) <= 4 and
            text in {'hola', 'hola!', 'buenos dias', 'buenas tardes', 'buenas noches'} and
            'qwen3.5:4b' in available):
        return Decision(2, 'qwen3.5:4b', 'evaluated_greeting', output=256, timeout=60)
    return Decision(3, 'qwen3.5:9b', 'quality_preserving_default')


class Admission:
    """One inference, bounded priority/FIFO queue. Running work is not preempted."""

    def __init__(self, limit=32):
        self.condition = threading.Condition()
        self.waiters = []
        self.busy = False
        self.sequence = 0
        self.limit = limit

    @contextmanager
    def lease(self, priority=0, timeout=30, cancel=None):
        if type(priority) is not int or not 0 <= priority <= 4:
            raise ValueError('Invalid priority')
        deadline = time.monotonic() + timeout
        with self.condition:
            if len(self.waiters) >= self.limit:
                raise TimeoutError('Queue full')
            self.sequence += 1
            ticket = (priority, self.sequence)
            heapq.heappush(self.waiters, ticket)
            try:
                while self.busy or self.waiters[0] != ticket:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or (cancel and cancel.is_set()):
                        raise TimeoutError('Admission expired')
                    self.condition.wait(min(remaining, 0.1))
                if cancel and cancel.is_set():
                    raise TimeoutError('Cancelled')
                heapq.heappop(self.waiters)
                self.busy = True
            except BaseException:
                self.waiters.remove(ticket)
                heapq.heapify(self.waiters)
                self.condition.notify_all()
                raise
        try:
            yield
        finally:
            with self.condition:
                self.busy = False
                self.condition.notify_all()


class ModelManager:
    """Conservative residency policy; never evicts a running model or preloads.

    Available memory is measured inside the service cgroup. The primary remains
    resident only with headroom. Optional models expire after five minutes.
    Direct Ollama clients bypass this policy and must be reported separately.
    """

    def __init__(self, reserve_bytes=4 * 1024**3):
        self.reserve = reserve_bytes
        self.failures = {}
        self.lock = threading.Lock()

    def keep_alive(self, model, available_bytes):
        if available_bytes is None or available_bytes < self.reserve:
            return '5m'
        return -1 if model == 'qwen3.5:9b' else '5m'

    def permitted(self, model):
        with self.lock:
            count, until = self.failures.get(model, (0, 0))
            return time.monotonic() >= until

    def completed(self, model, success):
        with self.lock:
            count, _ = self.failures.get(model, (0, 0))
            self.failures[model] = (0, 0) if success else (
                count + 1, time.monotonic() + 30 if count + 1 >= 3 else 0)


class Trace:
    """Only fixed stage names and numeric metrics; no prompts or tool arguments."""

    def __init__(self):
        self.request_id = str(uuid.uuid4())
        self.started = time.monotonic()
        self.stages = {}
        self.calls = 0

    @contextmanager
    def stage(self, name):
        if name not in {'routing', 'queue', 'upstream', 'send'}:
            raise ValueError('Unknown trace stage')
        started = time.monotonic()
        try:
            yield
        finally:
            self.stages[name + '_ms'] = round((time.monotonic() - started) * 1000, 3)

    def report(self, decision, final=None, ttft=None, error=None):
        final = final or {}
        row = {'schema': 1, 'request_id': self.request_id,
               'total_ms': round((time.monotonic() - self.started) * 1000, 3),
               'tier': decision.tier, 'reason': decision.reason,
               'model_calls': self.calls, **self.stages, 'ttft_ms': ttft}
        for key in ('load_duration', 'prompt_eval_duration', 'eval_duration',
                    'prompt_eval_count', 'eval_count'):
            value = final.get(key)
            if type(value) in (int, float) and value >= 0:
                row[key] = value
        for count, duration, label in [('eval_count', 'eval_duration', 'tokens_per_second'),
                ('prompt_eval_count', 'prompt_eval_duration', 'prompt_tokens_per_second')]:
            if row.get(duration, 0) > 0:
                row[label] = row.get(count, 0) / (row[duration] / 1e9)
        if error:
            row['error'] = error if error in {'upstream', 'timeout', 'client', 'invalid'} else 'internal'
        return row


def quantiles(rows):
    values = sorted(row['total_ms'] for row in rows)
    if not values:
        return {'n': 0}
    return {'n': len(values), **{name: values[min(len(values) - 1,
        max(0, math.ceil(len(values) * p) - 1))]
        for name, p in [('p50_ms', .5), ('p95_ms', .95), ('p99_ms', .99)]}}
