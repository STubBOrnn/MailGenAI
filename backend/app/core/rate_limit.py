"""A small in-memory rate limiter: at most N generations per user per minute.

Limitation (be honest about it in interviews): the counters live in this
process's memory. With several server processes, or after a restart, each
process counts separately. Production systems keep counters in Redis.
"""
import threading
import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int, window_seconds: float = 60.0):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()  # FastAPI runs sync routes in several threads

    def check(self, key: str) -> int | None:
        """Record a hit for `key`. Return None if allowed, or seconds to wait if blocked."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] >= self.window_seconds:
                hits.popleft()  # forget hits older than the window
            if len(hits) >= self.max_requests:
                return max(1, int(self.window_seconds - (now - hits[0])) + 1)
            hits.append(now)
            return None

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
