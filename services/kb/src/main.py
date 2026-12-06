"""M6 Knowledge Base (RAG) — hybrid BM25 + vector search with reranking.

Preserves explicit fixture responses for the thin-slice demo ids
(``idea_lecture_notes`` and ``idea_thin_evidence``) unless ``KB_FORCE_REAL=1``
is set, so ``scripts/thin_slice_check.py`` stays deterministic and clearly
flagged while all real searches hit the hybrid RAG index over >=1500 cards.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException

from schemas.models import EvidenceItem, IdeaCard, SearchRequest, SearchResponse
from services.kb.src.retriever import HybridKnowledgeBase

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SNAPSHOT = Path(os.getenv("KB_SNAPSHOT", ROOT / "data" / "kb_snapshot.jsonl"))
DEFAULT_FIXTURE = Path(
    os.getenv("KB_FIXTURE", Path(__file__).resolve().parents[1] / "fixtures" / "evidence.json")
)


def _load_fixture_ideas(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("ideas", {})


def create_app(
    *,
    snapshot_path: Path | None = None,
    fixture_path: Path | None = None,
) -> FastAPI:
    snap = snapshot_path if snapshot_path is not None else DEFAULT_SNAPSHOT
    fix = fixture_path if fixture_path is not None else DEFAULT_FIXTURE
    kb = HybridKnowledgeBase(snapshot_path=snap)
    fixture_ideas = _load_fixture_ideas(fix)
    metrics_state = {"searches": 0, "fixture_searches": 0, "ingests": 0}

    application = FastAPI(title="M6 Knowledge Base")
    application.state.kb = kb

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "M6 Knowledge Base"}

    @application.get("/ready")
    def ready() -> dict[str, Any]:
        return {
            "status": "ready",
            "service": "M6 Knowledge Base",
            "cards": kb.card_count,
            "chunks": kb.chunk_count,
        }

    @application.get("/metrics")
    def metrics() -> dict[str, Any]:
        return {
            "service": "M6 Knowledge Base",
            "cards": kb.card_count,
            "chunks": kb.chunk_count,
            **metrics_state,
        }

    @application.post("/search", response_model=SearchResponse)
    def search(request: SearchRequest) -> SearchResponse:
        metrics_state["searches"] += 1
        force_real = os.getenv("KB_FORCE_REAL") == "1"
        if not force_real and request.idea_id and request.idea_id in fixture_ideas:
            metrics_state["fixture_searches"] += 1
            items = [EvidenceItem(**item) for item in fixture_ideas[request.idea_id].get("items", [])]
            if request.filters.source:
                items = [item for item in items if item.source == request.filters.source]
            return SearchResponse(
                items=items[: request.limit],
                fixture=True,
                note="FIXTURE DATA — synthetic thin-slice fixture for recorded scorer tests.",
            )

        items = kb.search(
            request.query,
            filters=request.filters,
            limit=request.limit,
            mode="hybrid",
        )
        return SearchResponse(
            items=items,
            fixture=False,
            note=f"hybrid BM25+vector+rerank over {kb.card_count} cards",
        )

    @application.get("/cards/{card_id}")
    def get_card(card_id: str) -> dict[str, Any]:
        card = kb.get_card(card_id)
        if card is None:
            raise HTTPException(status_code=404, detail=f"card not found: {card_id}")
        return {
            "card": card.model_dump(mode="json"),
            "chunks": kb.get_card_chunks(card_id),
            "fixture": False,
        }

    @application.get("/freshness")
    def freshness() -> dict[str, Any]:
        return kb.freshness()

    @application.post("/ingest")
    def ingest(cards: list[IdeaCard]) -> dict[str, int]:
        metrics_state["ingests"] += 1
        return kb.ingest(cards)

    return application


app: FastAPI = create_app()
