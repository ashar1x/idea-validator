"""Per-domain rate limiting and response caching for M5 Tool Layer."""

from __future__ import annotations

import hashlib
import threading
import time
from collections import deque
from dataclasses import dataclass


class RateLimitExceeded(RuntimeError):
    """Raised when a domain exceeds its configured request quota."""


class DomainRateLimiter:
    """Sliding-window per-domain rate limiter."""

    def __init__(self, max_requests: int = 30, window_s: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_s = window_s
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = {}

    def check_and_record(self, domain: str, now: float | None = None) -> None:
        ts = now if now is not None else time.monotonic()
        cutoff = ts - self.window_s
        with self._lock:
            bucket = self._events.setdefault(domain, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                raise RateLimitExceeded(
                    f"rate limit exceeded for {domain}: {self.max_requests}/{self.window_s}s"
                )
            bucket.append(ts)


@dataclass
class CachedResponse:
    status_code: int
    content_type: str
    text: str
    flags: list[str]
    removed: int
    expires_at: float


class FetchCache:
    """In-memory TTL cache keyed by normalized URL."""

    def __init__(self, ttl_s: int = 900) -> None:
        self.ttl_s = ttl_s
        self._lock = threading.Lock()
        self._store: dict[str, CachedResponse] = {}

    @staticmethod
    def _key(url: str) -> str:
        return hashlib.sha256(url.encode("utf-8")).hexdigest()

    def get(self, url: str) -> CachedResponse | None:
        key = self._key(url)
        now = time.monotonic()
        with self._lock:
            item = self._store.get(key)
            if item is None:
                return None
            if item.expires_at <= now:
                del self._store[key]
                return None
            return item

    def put(
        self,
        url: str,
        *,
        status_code: int,
        content_type: str,
        text: str,
        flags: list[str],
        removed: int,
    ) -> None:
        key = self._key(url)
        with self._lock:
            self._store[key] = CachedResponse(
                status_code=status_code,
                content_type=content_type,
                text=text,
                flags=list(flags),
                removed=removed,
                expires_at=time.monotonic() + self.ttl_s,
            )
