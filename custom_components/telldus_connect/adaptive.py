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
        self.learned_minimum = self.minimum
        self.floor_clean_since = None

    def export_state(self):
        """Persist only bounded policy values, never monotonic timestamps."""
        return {'learned_minimum': self.learned_minimum, 'interval': self.interval}

    def restore_state(self, data):
        """Invalid or missing stored state leaves the normal startup defaults."""
        if not self.enabled or not isinstance(data, dict):
            return False
        floor, interval = data.get('learned_minimum'), data.get('interval')
        if (type(floor) is not int or type(interval) is not int or
                not self.minimum <= floor <= interval <= self.maximum or
                floor % 15 != 0 or interval % 15 != 0):
            return False
        self.learned_minimum, self.interval = floor, interval
        self.clean_since = self.clock()
        self.floor_clean_since = None
        self.successful_polls = 0
        # A restart must not immediately probe a known failed boundary.
        self.hold_until = self.clean_since + 7200 if floor > self.minimum else self.clean_since
        return True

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
            self.floor_clean_since = None
            self.clean_since = now
            self.hold_until = max(self.hold_until, now + 7200)
            self.successful_polls = 0
        if local_limited and self.enabled:
            self.learned_minimum = min(self.maximum, max(self.learned_minimum, self.interval + 15))
            self.interval = min(self.maximum, max(120, self.interval * 2, self.learned_minimum))
            reason = 'endpoint_429'
        if not success:
            self.floor_clean_since = None
            self.clean_since = now
            self.successful_polls = 0
        elif not global_limited:
            self.successful_polls += 1
            if (self.enabled and self.learned_minimum > self.minimum and
                    self.interval == self.learned_minimum and now >= self.hold_until):
                if self.floor_clean_since is None:
                    self.floor_clean_since = now
            else:
                self.floor_clean_since = None
            if (self.enabled and now >= self.hold_until and
                now - self.clean_since >= 1800 and self.successful_polls >= 10):
                if (self.floor_clean_since is not None and
                        now - self.floor_clean_since >= 7 * 86400):
                    self.learned_minimum = max(self.minimum, self.learned_minimum - 15)
                    self.floor_clean_since = None
                    reason = 'boundary_reprobe'
                self.interval = max(self.learned_minimum, self.interval - 15)
                self.clean_since = now
                self.successful_polls = 0
                reason = reason or 'clean_window'
        if old != self.interval:
            self.changes.append({'from_seconds':old,'to_seconds':self.interval,
                                 'reason':reason,'monotonic_seconds':round(now,1)})
        return self.interval

    def snapshot(self):
        now = self.clock()
        return {'enabled':self.enabled,'interval_seconds':self.interval,
                'minimum_seconds':self.minimum,'learned_minimum_seconds':self.learned_minimum,
                'boundary_reprobe_clean_seconds':round(now-self.floor_clean_since,1) if self.floor_clean_since is not None else 0,'maximum_seconds':self.maximum if self.enabled else self.interval,
                'clean_seconds':round(now-self.clean_since,1),
                'hold_remaining_seconds':round(max(0,self.hold_until-now),1),
                'successful_polls_in_window':self.successful_polls,
                'interval_changes':[dict(c,age_seconds=round(now-c['monotonic_seconds'],1)) for c in self.changes]}
