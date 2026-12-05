"""M5 Tool Layer — the single controlled exit to the internet."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from services.tools.src.policy import (
    DEFAULT_ALLOWLIST,
    USER_AGENT,
    RobotsPolicy,
    validate_allowed_url,
)
from services.tools.src.rate_limit import DomainRateLimiter, FetchCache, RateLimitExceeded
from services.tools.src.sanitizer import sanitize_text

HttpFetchFn = Callable[[str, dict[str, str], float], tuple[int, str, str]]


class FetchRequest(BaseModel):
    url: str
    timeout_s: float = Field(default=10.0, gt=0, le=30.0)
    bypass_cache: bool = False
    headers: dict[str, str] = Field(default_factory=dict)


class FetchResponse(BaseModel):
    url: str
    domain: str
    status_code: int
    content_type: str = "text/plain"
    text: str
    cached: bool = False
    is_data: bool = True
    sanitized: bool = True
    flags: list[str] = Field(default_factory=list)
    removed: int = 0


def _default_http_fetch(url: str, headers: dict[str, str], timeout_s: float) -> tuple[int, str, str]:
    merged_headers = {"User-Agent": USER_AGENT, **headers}
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            with httpx.Client(timeout=timeout_s, follow_redirects=False) as client:
                resp = client.get(url, headers=merged_headers)
            if resp.status_code in {429, 500, 502, 503, 504} and attempt == 0:
                continue
            content_type = resp.headers.get("content-type", "text/plain")
            return resp.status_code, content_type, resp.text
        except httpx.HTTPError as exc:
            last_exc = exc
    raise RuntimeError(f"upstream fetch failed: {last_exc}")


def create_app(
    *,
    allowlist: frozenset[str] = DEFAULT_ALLOWLIST,
    robots_policy: RobotsPolicy | None = None,
    rate_limiter: DomainRateLimiter | None = None,
    cache: FetchCache | None = None,
    http_fetch: HttpFetchFn | None = None,
) -> FastAPI:
    robots = robots_policy or RobotsPolicy()
    limiter = rate_limiter or DomainRateLimiter()
    resp_cache = cache or FetchCache()
    fetcher = http_fetch or _default_http_fetch

    application = FastAPI(title="M5 Tool Layer")
    stats: dict[str, int] = {
        "requests": 0,
        "cache_hits": 0,
        "blocked_domain": 0,
        "blocked_robots": 0,
        "rate_limited": 0,
        "sanitized_injections": 0,
    }

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "M5 Tool Layer"}

    @application.get("/ready")
    def ready() -> dict[str, Any]:
        return {
            "status": "ready",
            "service": "M5 Tool Layer",
            "allowlisted_domains": len(allowlist),
        }

    @application.get("/metrics")
    def metrics() -> dict[str, Any]:
        return {"service": "M5 Tool Layer", **stats}

    @application.post("/fetch", response_model=FetchResponse)
    def fetch(request: FetchRequest) -> FetchResponse:
        stats["requests"] += 1
        try:
            domain = validate_allowed_url(request.url, allowlist=allowlist)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except PermissionError as exc:
            stats["blocked_domain"] += 1
            raise HTTPException(status_code=403, detail=str(exc)) from exc

        if not request.bypass_cache:
            cached = resp_cache.get(request.url)
            if cached is not None:
                stats["cache_hits"] += 1
                return FetchResponse(
                    url=request.url,
                    domain=domain,
                    status_code=cached.status_code,
                    content_type=cached.content_type,
                    text=cached.text,
                    cached=True,
                    is_data=True,
                    sanitized=True,
                    flags=cached.flags,
                    removed=cached.removed,
                )

        if not robots.allowed(request.url, USER_AGENT):
            stats["blocked_robots"] += 1
            raise HTTPException(status_code=403, detail=f"blocked by robots.txt: {request.url}")

        try:
            limiter.check_and_record(domain)
        except RateLimitExceeded as exc:
            stats["rate_limited"] += 1
            raise HTTPException(status_code=429, detail=str(exc)) from exc

        try:
            merged_headers = {"User-Agent": USER_AGENT, **request.headers}
            status_code, content_type, raw_text = fetcher(
                request.url, merged_headers, request.timeout_s
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        cleaned, flags, removed = sanitize_text(raw_text)
        stats["sanitized_injections"] += removed
        resp_cache.put(
            request.url,
            status_code=status_code,
            content_type=content_type,
            text=cleaned,
            flags=flags,
            removed=removed,
        )
        return FetchResponse(
            url=request.url,
            domain=domain,
            status_code=status_code,
            content_type=content_type,
            text=cleaned,
            cached=False,
            is_data=True,
            sanitized=True,
            flags=flags,
            removed=removed,
        )

    return application


app: FastAPI = create_app()
