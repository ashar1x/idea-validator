"""Tests for M6i repeatable ingestion pipeline."""

from __future__ import annotations

from pathlib import Path

from jobs.ingestion.pipeline import chunk_card, ingest_cards, load_snapshot, write_snapshot
from jobs.ingestion.seed_snapshot import generate_cards
from schemas.models import IdeaCard


def test_snapshot_has_at_least_1500_cards_and_3_sources() -> None:
    snap = Path(__file__).resolve().parents[2] / "data" / "kb_snapshot.jsonl"
    cards = load_snapshot(snap)
    assert len(cards) >= 1500
    sources = {c.source for c in cards}
    assert len(sources) >= 3


def test_ingestion_is_repeatable_with_zero_duplicates(tmp_path: Path) -> None:
    batch = generate_cards(40)
    merged1, chunks1, stats1 = ingest_cards(batch, existing=[])
    assert stats1.added == 40
    assert stats1.dropped_duplicates == 0
    assert len(chunks1) >= 40
    assert all(ch["evidence_id"].startswith(f"{ch['card_id']}#c") for ch in chunks1)

    snap_file = tmp_path / "snapshot.jsonl"
    write_snapshot(snap_file, merged1)
    reloaded = load_snapshot(snap_file)

    # Re-ingest exact same batch plus a URL-variant duplicate
    dup_variant = IdeaCard(**{**batch[0].model_dump(), "id": "card_clone_999"})
    merged2, _chunks2, stats2 = ingest_cards([*batch, dup_variant], existing=reloaded)
    assert stats2.added == 0
    assert stats2.dropped_duplicates == len(batch) + 1
    assert len(merged2) == len(merged1)


def test_chunk_card_preserves_card_id() -> None:
    card = IdeaCard(
        id="card_test_1",
        name="TestApp",
        summary="First sentence. Second sentence.",
        problem="A third sentence describing a concrete pain point.",
        source="hackernews",
        url="https://example.com/1",
    )
    chunks = chunk_card(card, max_chars=60)
    assert len(chunks) >= 2
    assert [c["evidence_id"] for c in chunks] == [f"card_test_1#c{i}" for i in range(len(chunks))]
