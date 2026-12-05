"""Bounded, content-free activity feed. Never performs I/O on inference threads."""
from collections import deque
import threading
import time
import uuid

STATES = {'idle', 'routing', 'processing', 'generating', 'memory', 'tools', 'error'}


class NeuralEvents:
    def __init__(self):
        self.lock = threading.Lock()
        self.epoch = uuid.uuid4().hex
        self.events = deque(maxlen=128)
        self.active = {}
        self.sequence = 0
        self.last = None
        self.last_pulse = {}

    def emit(self, request_id, state, model=None, action=None):
        if state not in STATES or model not in {None, 'qwen3.5:2b', 'qwen3.5:4b', 'qwen3.5:9b'}:
            raise ValueError('Unsupported neural event')
        with self.lock:
            now = time.monotonic()
            if state == 'generating' and now - self.last_pulse.get(request_id, 0) < .25:
                return
            if state == 'generating':
                self.last_pulse[request_id] = now
            self.sequence += 1
            event = {'id': self.sequence, 'request_id': request_id, 'state': state,
                     'model': model, 'at': time.time()}
            if action in {'tool_result', 'fallback', 'completed', 'failed'}:
                event['action'] = action
            self.events.append(event)
            if state in {'idle', 'error'}:
                self.active.pop(request_id, None)
                self.last_pulse.pop(request_id, None)
            else:
                self.active[request_id] = event

    def finish(self, request_id, report, model):
        # Explicit allowlist: Trace must never expose messages or tool arguments.
        keys = ('total_ms', 'ttft_ms', 'tokens_per_second', 'eval_count', 'model_calls', 'error')
        with self.lock:
            self.last = {key: report[key] for key in keys if key in report}
            self.last.update(model=model, at=time.time())
        self.emit(request_id, 'error' if report.get('error') else 'idle', model,
                  'failed' if report.get('error') else 'completed')

    def snapshot(self, after=0):
        with self.lock:
            return {'schema': 1, 'epoch': self.epoch, 'cursor': self.sequence,
                    'reset_required': bool(self.events and after < self.events[0]['id'] - 1)
                                      or after > self.sequence,
                    'events': [dict(e) for e in self.events if e['id'] > after],
                    'active': [dict(e) for e in self.active.values()],
                    'last': dict(self.last) if self.last else None}
