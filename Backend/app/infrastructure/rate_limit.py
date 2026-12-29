"""Small process-local auth guard. Multi-instance deployments need a shared edge limit."""

import threading
import time
from collections import deque


class AuthRateLimiter:
    def __init__(self):
        self._entries, self._lock = {}, threading.Lock()

    def admit(self, key, limit, window):
        now = time.monotonic()
        with self._lock:
            if len(self._entries) > 10000:
                self._entries = {k: q for k, q in self._entries.items() if q and q[-1] > now - 3600}
                if len(self._entries) > 10000:
                    return 60
            q = self._entries.setdefault(key, deque())
            while q and q[0] <= now - window:
                q.popleft()
            if len(q) >= limit:
                return max(1, int(window - (now - q[0])) + 1)
            q.append(now)
            return 0
