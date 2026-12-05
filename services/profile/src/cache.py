"""Version-aware Redis cache with TTL and in-memory fallback (ADR 0003).

Cache keys always include profile_id and rubric_version (+ engine_version) so
stale verdicts never survive a profile edit or rubric/rule change.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from typing import Any

import redis


def hash_payload(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def verdict_cache_key(
    profile_id: str,
    rubric_version: str,
    engine_version: str,
    idea_hash: str,
    profile_version: str = "1",
) -> str:
    return f"verdict:{profile_id}:pv{profile_version}:{rubric_version}:{engine_version}:{idea_hash}"


def retrieval_cache_key(profile_id: str, rubric_version: str, query_hash: str) -> str:
    return f"retrieval:{profile_id}:{rubric_version}:{query_hash}"


class VersionedCache:
    def __init__(self, redis_url: str | None = None, default_ttl_s: int = 1800) -> None:
        self.redis_url = redis_url if redis_url is not None else os.getenv("REDIS_URL", "")
        self.default_ttl_s = default_ttl_s
        self._lock = threading.Lock()
        self._memory: dict[str, tuple[float, str]] = {}
        self._client: redis.Redis | None = None
        self.hits = 0
        self.misses = 0
        self.invalidations = 0

        if self.redis_url:
            try:
                client = redis.Redis.from_url(self.redis_url, decode_responses=True, socket_timeout=1.0)
                client.ping()
                self._client = client
            except Exception:
                self._client = None

    @property
    def backend(self) -> str:
        return "redis" if self._client is not None else "memory-ttl"

    def is_reachable(self) -> bool:
        if self._client is None:
            return True
        try:
            return bool(self._client.ping())
        except Exception:
            return False

    def get_json(self, key: str) -> tuple[dict[str, Any] | None, bool]:
        raw: str | None = None
        if self._client is not None:
            try:
                val = self._client.get(key)
                raw = str(val) if val is not None else None
            except Exception:
                raw = None
        else:
            now = time.monotonic()
            with self._lock:
                entry = self._memory.get(key)
                if entry is not None:
                    expires_at, stored = entry
                    if expires_at > now:
                        raw = stored
                    else:
                        del self._memory[key]
        if raw is None:
            with self._lock:
                self.misses += 1
            return None, False
        with self._lock:
            self.hits += 1
        return json.loads(raw), True

    def set_json(self, key: str, value: dict[str, Any], ttl_s: int | None = None) -> None:
        ttl = ttl_s if ttl_s is not None else self.default_ttl_s
        serialized = json.dumps(value)
        if self._client is not None:
            try:
                self._client.setex(key, ttl, serialized)
                return
            except Exception:
                pass
        expires_at = time.monotonic() + ttl
        with self._lock:
            self._memory[key] = (expires_at, serialized)

    def invalidate_prefix(self, prefix: str) -> int:
        removed = 0
        if self._client is not None:
            try:
                keys = list(self._client.scan_iter(match=f"{prefix}*"))
                if keys:
                    deleted = self._client.delete(*keys)
                    removed += len(keys) if deleted else 0
            except Exception:
                pass
        with self._lock:
            stale = [k for k in self._memory if k.startswith(prefix)]
            for key in stale:
                del self._memory[key]
            removed += len(stale)
            self.invalidations += removed
        return removed

    def stats(self) -> dict[str, Any]:
        with self._lock:
            total = self.hits + self.misses
            return {
                "backend": self.backend,
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate": round(self.hits / total, 4) if total else 0.0,
                "invalidations": self.invalidations,
            }
