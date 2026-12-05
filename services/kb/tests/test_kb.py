"""Unit and API tests for M6 Knowledge Base (RAG)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from services.kb.src.main import create_app


def test_kb_hybrid_search_filters_and_freshness() -> None:
    app = create_app()
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    ready = client.get("/ready").json()
    assert ready["cards"] >= 1500

    res = client.post(
        "/search",
        json={"query": "slow CSV export complaints", "limit": 5},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["fixture"] is False
    assert len(body["items"]) == 5
    assert body["items"][0]["card_id"] == "card_8f21"
    assert body["items"][0]["evidence_id"].startswith("card_8f21#c")

    # Filter by source & date
    filtered = client.post(
        "/search",
        json={
            "query": "privacy homework",
            "filters": {"source": "reddit", "niche": "education", "after": "2026-10-01"},
            "limit": 5,
        },
    )
    assert filtered.status_code == 200
    f_items = filtered.json()["items"]
    assert f_items
    assert all(item["source"] == "reddit" for item in f_items)
    assert any(item["card_id"] == "card_8201" for item in f_items)

    # Freshness endpoint
    fresh = client.get("/freshness").json()
    assert fresh["cards"] >= 1500
    assert len(fresh["sources"]) >= 3

    # Single card lookup
    card_resp = client.get("/cards/card_8f21")
    assert card_resp.status_code == 200
    assert card_resp.json()["card"]["id"] == "card_8f21"
    assert len(card_resp.json()["chunks"]) >= 1


def test_kb_live_ingest_deduplicates() -> None:
    app = create_app()
    client = TestClient(app)
    card_payload = {
        "id": "card_live_01",
        "name": "LiveCard",
        "summary": "Live summary",
        "problem": "Live problem statement",
        "source": "github",
        "url": "https://github.com/live/card-01",
    }
    first = client.post("/ingest", json=[card_payload]).json()
    second = client.post("/ingest", json=[card_payload]).json()
    assert first["added"] == 1
    assert second["added"] == 0
    assert second["dropped_duplicates"] == 1
