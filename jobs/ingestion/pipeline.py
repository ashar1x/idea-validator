"""Repeatable M6i card ingestion pipeline: dedupe, chunk, index, freshness."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from schemas.models import IdeaCard


def _content_hash(card: IdeaCard) -> str:
    body = " ".join(
        part.strip().lower()
        for part in (card.name, card.summary, card.problem, card.text)
        if part
    )
    normalized = re.sub(r"\s+", " ", body)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def _url_key(card: IdeaCard) -> tuple[str, str]:
    return (card.source.strip().lower(), card.url.strip().rstrip("/").lower())


def chunk_card(card: IdeaCard, max_chars: int = 240) -> list[dict[str, Any]]:
    """Split a card into stable chunks while preserving card_id#cN citation ids."""
    raw_parts = [
        part.strip()
        for part in [card.problem, card.summary, card.text]
        if part and part.strip()
    ]
    combined = " ".join(dict.fromkeys(raw_parts))
    if not combined:
        combined = card.name

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", combined) if s.strip()]
    chunks: list[str] = []
    current = ""
    for sent in sentences:
        if len(current) + len(sent) + 1 <= max_chars:
            current = f"{current} {sent}".strip()
        else:
            if current:
                chunks.append(current)
            current = sent[:max_chars]
    if current:
        chunks.append(current)
    if not chunks:
        chunks = [combined[:max_chars]]

    return [
        {
            "evidence_id": f"{card.id}#c{idx}",
            "card_id": card.id,
            "chunk_index": idx,
            "quote": text,
            "source": card.source,
            "url": card.url,
            "niche_tags": list(card.niche_tags),
            "published_at": card.published_at,
            "fetched_at": card.fetched_at,
        }
        for idx, text in enumerate(chunks)
    ]


@dataclass
class IngestionStats:
    run_id: str
    total_input: int = 0
    added: int = 0
    dropped_duplicates: int = 0
    total_cards: int = 0
    total_chunks: int = 0
    by_source: dict[str, int] = field(default_factory=dict)
    by_niche: dict[str, int] = field(default_factory=dict)


def load_snapshot(path: Path) -> list[IdeaCard]:
    if not path.exists():
        return []
    cards: list[IdeaCard] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        cards.append(IdeaCard(**json.loads(line)))
    return cards


def write_snapshot(path: Path, cards: list[IdeaCard]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(card.model_dump(mode="json"), ensure_ascii=False) for card in cards]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def ingest_cards(
    incoming: list[IdeaCard],
    existing: list[IdeaCard] | None = None,
    *,
    run_id: str | None = None,
) -> tuple[list[IdeaCard], list[dict[str, Any]], IngestionStats]:
    """Deduplicate by id, (source, url), and content hash; chunk with card_id."""
    rid = run_id or f"ing_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    seen_ids: set[str] = set()
    seen_urls: set[tuple[str, str]] = set()
    seen_hashes: set[str] = set()
    merged: list[IdeaCard] = []

    for card in existing or []:
        seen_ids.add(card.id)
        seen_urls.add(_url_key(card))
        seen_hashes.add(_content_hash(card))
        merged.append(card)

    added = 0
    dropped = 0
    for card in incoming:
        ukey = _url_key(card)
        chash = _content_hash(card)
        if card.id in seen_ids or ukey in seen_urls or chash in seen_hashes:
            dropped += 1
            continue
        seen_ids.add(card.id)
        seen_urls.add(ukey)
        seen_hashes.add(chash)
        merged.append(card)
        added += 1

    chunks: list[dict[str, Any]] = []
    source_counts: Counter[str] = Counter()
    niche_counts: Counter[str] = Counter()
    for card in merged:
        chunks.extend(chunk_card(card))
        source_counts[card.source] += 1
        for tag in card.niche_tags:
            niche_counts[tag] += 1

    stats = IngestionStats(
        run_id=rid,
        total_input=len(incoming),
        added=added,
        dropped_duplicates=dropped,
        total_cards=len(merged),
        total_chunks=len(chunks),
        by_source=dict(sorted(source_counts.items())),
        by_niche=dict(sorted(niche_counts.items())),
    )
    return merged, chunks, stats


def build_freshness_report(cards: list[IdeaCard], stats: IngestionStats) -> dict[str, Any]:
    dates = sorted(d for card in cards if (d := (card.published_at or card.fetched_at)))
    return {
        "run_id": stats.run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_cards": stats.total_cards,
        "total_chunks": stats.total_chunks,
        "added": stats.added,
        "dropped_duplicates": stats.dropped_duplicates,
        "sources_count": len(stats.by_source),
        "by_source": stats.by_source,
        "niches_count": len(stats.by_niche),
        "top_niches": dict(Counter(stats.by_niche).most_common(12)),
        "oldest_date": dates[0] if dates else None,
        "newest_date": dates[-1] if dates else None,
    }
