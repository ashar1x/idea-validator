"""M6 Knowledge Base — STUB that honours the shared contract with FIXTURE data.

This is Aun's module. It exists only so the end-to-end path runs; Aun replaces it
with hybrid retrieval over the real knowledge base. Every response says fixture=true.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import FastAPI

from schemas.models import EvidenceItem, SearchRequest, SearchResponse
from services.common.app import make_app

FIXTURE_PATH = Path(
    os.getenv("KB_FIXTURE", Path(__file__).resolve().parents[1] / "fixtures" / "evidence.json")
)

app: FastAPI = make_app("M6 Knowledge Base", ready_note="STUB: fixture data, not real retrieval")


def _load() -> dict:
    with open(FIXTURE_PATH, encoding="utf-8") as fh:
        return json.load(fh)


@app.post("/search", response_model=SearchResponse)
def search(request: SearchRequest) -> SearchResponse:
    data = _load()
    ideas = data.get("ideas", {})
    idea = ideas.get(request.idea_id or "", {})
    items = [EvidenceItem(**item) for item in idea.get("items", [])]
    if request.filters.source:
        items = [item for item in items if item.source == request.filters.source]
    return SearchResponse(
        items=items[: request.limit],
        fixture=True,
        note="FIXTURE DATA — synthetic, not fetched from any source. Replace with M6.",
    )


@app.get("/cards/{card_id}")
def card(card_id: str) -> dict:
    return {"card_id": card_id, "status": "STUB", "fixture": True}


@app.get("/freshness")
def freshness() -> dict:
    return {"status": "STUB", "fixture": True, "cards": 0, "note": "not measured"}
