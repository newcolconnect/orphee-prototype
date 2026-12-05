"""ORPHÉE — limiteur de débit en mémoire (fenêtre glissante).

Suffisant pour une instance unique. En multi-instance, remplacer par Redis.
"""
from __future__ import annotations

import time
from collections import deque
from threading import Lock

from .config import settings


class _Window:
    __slots__ = ("times",)

    def __init__(self) -> None:
        self.times: deque[float] = deque()


class RateLimiter:
    def __init__(self) -> None:
        self._lock = Lock()
        self._buckets: dict[str, _Window] = {}

    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        """Enregistre une tentative. Retourne (autorisé, secondes avant réessai)."""
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = self._buckets[key] = _Window()
            while bucket.times and bucket.times[0] <= now - window_seconds:
                bucket.times.popleft()
            if len(bucket.times) >= limit:
                return False, max(1, int(window_seconds - (now - bucket.times[0])) + 1)
            bucket.times.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


limiter = RateLimiter()


def client_ip(request) -> str:
    if settings.trust_proxy:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "inconnu"
