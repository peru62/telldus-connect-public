"""Local-only API statistics; no credentials or response payloads retained."""
from datetime import datetime, timezone
from collections import Counter
import time

class Metrics:
    def __init__(self):
        self.requests = self.successes = self.rate_limited = self.transport_errors = 0
        self.total_ms = 0.0
        self.last_success = None
        self.last_status = None
        self.endpoints = {}

    def record(self, endpoint, status, elapsed_ms):
        self.requests += 1
        self.total_ms += elapsed_ms
        self.last_status = status
        self.endpoints.setdefault(endpoint, Counter())[str(status) if status is not None else 'transport_error'] += 1
        if status is None:
            self.transport_errors += 1
        elif status == 429:
            self.rate_limited += 1
        elif 200 <= status < 300:
            self.successes += 1
            self.last_success = datetime.now(timezone.utc)

    def snapshot(self):
        return {'requests': self.requests, 'http_successes': self.successes,
                'http_429': self.rate_limited, 'transport_errors': self.transport_errors,
                'success_rate': round(100*self.successes/self.requests, 2) if self.requests else None,
                'average_response_ms': round(self.total_ms/self.requests, 1) if self.requests else None,
                'last_success': self.last_success.isoformat() if self.last_success else None,
                'last_status': self.last_status, 'endpoints': {k:dict(v) for k,v in self.endpoints.items()}}
