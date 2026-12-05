"""M5-only HTTP client and IdeaCard normalizer for M4 Scout agents.

Scouts must never open direct sockets to the internet; every external URL is
fetched via M5 POST /fetch so allow-list, rate limits, robots.txt, caching and
injection sanitisation are always enforced.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from typing import Any

import httpx

from schemas.models import IdeaCard

TOOLS_URL = os.getenv("TOOLS_URL", "http://tools:8000")


def stable_card_id(source: str, url: str) -> str:
    digest = hashlib.sha256(f"{source}:{url}".encode("utf-8")).hexdigest()[:12]
    return f"card_{digest}"


def utc_date() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class ToolsGatewayClient:
    """Routes all scout requests exclusively through M5 POST /fetch."""

    def __init__(self, tools_url: str | None = None, http_client: httpx.Client | None = None) -> None:
        raw_url = tools_url if tools_url is not None else (os.getenv("TOOLS_URL") or TOOLS_URL)
        self.tools_url = raw_url.rstrip("/")
        self._client = http_client

    def fetch_json(self, url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
        payload = {"url": url, "headers": headers or {}}
        if self._client is not None:
            resp = self._client.post("/fetch", json=payload)
        else:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(f"{self.tools_url}/fetch", json=payload)
        resp.raise_for_status()
        body = resp.json()
        text = body.get("text", "")
        parsed = json.loads(text) if text else {}
        return {"data": parsed, "flags": body.get("flags", []), "cached": body.get("cached", False)}


def normalize_card(
    *,
    name: str,
    summary: str,
    problem: str,
    customer: str,
    niche_tags: list[str],
    source: str,
    url: str,
    published_at: str | None = None,
    stage: str = "launched",
    text: str = "",
) -> IdeaCard:
    return IdeaCard(
        id=stable_card_id(source, url),
        name=name[:120] or "Untitled",
        summary=summary[:300],
        problem=problem[:400],
        customer=customer[:120],
        niche_tags=[t.lower().strip() for t in niche_tags if t.strip()],
        stage=stage,
        funding_usd=None,
        source=source,
        url=url,
        published_at=published_at,
        fetched_at=utc_date(),
        text=(text or f"{name}. {summary} {problem}").strip(),
    )
