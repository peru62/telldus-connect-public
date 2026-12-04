"""Conservative per-endpoint polling adaptation; no network or HA dependencies."""
from collections import deque
import time

class AdaptivePolling:
    def __init__(self, endpoint, initial, metrics, clock=time.monotonic):
        self.endpoint, self.metrics, self.clock = endpoint, metrics, clock
        self.interval = initial
        self.minimum = {'devices/list':60, 'sensors/list':90}.get(endpoint, initial)
        self.maximum = max(initial, 300)
        self.enabled = endpoint in ('devices/list','sensors/list')
        self.clean_since = clock()
        self.hold_until = self.clean_since
        self.seen_global = metrics.rate_limited
        self.seen_local = self._local_count()
        self.changes = deque(maxlen=50)
        self.successful_polls = 0

    def _local_count(self):
        return self.metrics.endpoints.get(self.endpoint, {}).get('429', 0)

    def observe(self, success):
        now = self.clock()
        global_count, local_count = self.metrics.rate_limited, self._local_count()
        local_limited = local_count > self.seen_local
        global_limited = global_count > self.seen_global
        self.seen_local, self.seen_global = local_count, global_count
        old = self.interval
        reason = None
        if global_limited:
            self.clean_since = now
            self.hold_until = max(self.hold_until, now + 7200)
            self.successful_polls = 0
        if local_limited and self.enabled:
            self.interval = min(self.maximum, max(120, self.interval * 2))
            reason = 'endpoint_429'
        if not success:
            self.clean_since = now
            self.successful_polls = 0
        elif not global_limited:
            self.successful_polls += 1
            if (self.enabled and now >= self.hold_until and
                now - self.clean_since >= 1800 and self.successful_polls >= 10):
                self.interval = max(self.minimum, self.interval - 15)
                self.clean_since = now
                self.successful_polls = 0
                reason = 'clean_window'
        if old != self.interval:
            self.changes.append({'from_seconds':old,'to_seconds':self.interval,
                                 'reason':reason,'monotonic_seconds':round(now,1)})
        return self.interval

    def snapshot(self):
        now = self.clock()
        return {'enabled':self.enabled,'interval_seconds':self.interval,
                'minimum_seconds':self.minimum,'maximum_seconds':self.maximum if self.enabled else self.interval,
                'clean_seconds':round(now-self.clean_since,1),
                'hold_remaining_seconds':round(max(0,self.hold_until-now),1),
                'successful_polls_in_window':self.successful_polls,
                'interval_changes':[dict(c,age_seconds=round(now-c['monotonic_seconds'],1)) for c in self.changes]}
