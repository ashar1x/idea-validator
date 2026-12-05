"""Resilient multi-source scout runner with per-source isolation."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from schemas.models import IdeaCard
from services.scouts.src.client import ToolsGatewayClient
from services.scouts.src.connectors import fetch_github, fetch_hackernews, fetch_reddit

ConnectorFn = Callable[[ToolsGatewayClient, int], list[IdeaCard]]

SOURCE_ALIASES: dict[str, str] = {
    "hn": "hackernews",
    "hackernews": "hackernews",
    "gh": "github",
    "github": "github",
    "reddit": "reddit",
}


@dataclass
class ScoutRunResult:
    cards: list[IdeaCard] = field(default_factory=list)
    counts_by_source: dict[str, int] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)


def default_connectors() -> dict[str, ConnectorFn]:
    return {
        "hackernews": lambda gw, limit: fetch_hackernews(gw, limit=limit),
        "github": lambda gw, limit: fetch_github(gw, limit=limit),
        "reddit": lambda gw, limit: fetch_reddit(gw, limit=limit),
    }


def run_scouts(
    gateway: ToolsGatewayClient,
    *,
    sources: list[str] | None = None,
    limit_per_source: int = 10,
    connectors: dict[str, ConnectorFn] | None = None,
) -> ScoutRunResult:
    registry = connectors or default_connectors()
    selected = sources or list(registry.keys())
    result = ScoutRunResult()

    for raw_source in selected:
        canonical = SOURCE_ALIASES.get(raw_source.lower(), raw_source.lower())
        fn = registry.get(canonical)
        if fn is None:
            result.errors[canonical] = f"unknown source: {raw_source}"
            continue
        try:
            fetched = fn(gateway, limit_per_source)
            result.cards.extend(fetched)
            result.counts_by_source[canonical] = len(fetched)
        except Exception as exc:
            # One failing source must never abort the whole scheduled or on-demand run.
            result.counts_by_source[canonical] = 0
            result.errors[canonical] = str(exc)

    return result
