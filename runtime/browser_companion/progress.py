"""Metadata-only coverage reports. A client claim never grants access or proves completeness."""
import math
import uuid


def normalize(value, source_since, now):
    fields = {'job_id', 'start', 'end', 'status', 'scanned', 'filtered', 'prepared', 'windows_done'}
    if not isinstance(value, dict) or set(value) != fields or str(uuid.UUID(value['job_id'])) != value['job_id']:
        raise ValueError('Closed progress report required')
    if value['status'] not in {'running', 'complete', 'delivered', 'paused_limit', 'paused_expired', 'paused'}:
        raise ValueError('Unknown import state')
    for key in ['scanned', 'filtered', 'prepared', 'windows_done']:
        if type(value[key]) is not int or not 0 <= value[key] <= 2**31 - 1:
            raise ValueError('Bounded nonnegative counters required')
    for key in ['start', 'end']:
        if type(value[key]) not in {int, float} or not math.isfinite(value[key]):
            raise ValueError('Finite source dates required')
    if not source_since * 1000 <= value['start'] <= value['end'] <= (now + 300) * 1000:
        raise PermissionError('Progress is outside the authorized historical period')
    return {**value, 'provenance': 'browser_reported', 'complete_history_verified': False}
