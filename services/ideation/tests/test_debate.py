"""Tests for M8 debate loop: 3-round cap, evidence citations, and dropped ideas."""

from __future__ import annotations

from fastapi.testclient import TestClient

from schemas.models import EvidenceItem, NicheGap, Profile
from services.ideation.src.main import create_app


def _profile(hours_per_week: float = 10.0) -> Profile:
    return Profile(
        user_id="u_aun",
        skills=["python", "fastapi", "react"],
        hours_per_week=hours_per_week,
        weeks_available=12,
        team_size=1,
        compute="laptop",
        goal="portfolio",
        interests=["devtools", "education"],
    )


def test_debate_caps_at_3_rounds_and_cites_evidence() -> None:
    evidence = [
        EvidenceItem(
            evidence_id="card_8f21#c0",
            card_id="card_8f21",
            quote="Slow CSV export complaints from analytics users when downloading rows.",
            source="hackernews",
            url="https://news.ycombinator.com/item?id=800021",
        ),
        EvidenceItem(
            evidence_id="card_77a1#c0",
            card_id="card_77a1",
            quote="Offline mode missing in note apps breaks studying on trains.",
            source="reddit",
            url="https://www.reddit.com/r/productivity/comments/77a1",
        ),
    ]
    gaps = [
        NicheGap(
            gap_id="gap_devtools_01",
            niche_id="devtools",
            statement="Slow CSV export complaints from analytics users.",
            evidence_ids=["card_8f21"],
            demand_count=3,
            supply_count=0,
            opportunity=3.0,
        )
    ]

    client = TestClient(create_app())
    assert client.get("/health").status_code == 200
    assert client.get("/ready").json()["max_rounds"] == 3

    resp = client.post(
        "/ideas",
        json={
            "profile": _profile().model_dump(mode="json"),
            "niche_wish": "devtools",
            "gaps": [g.model_dump(mode="json") for g in gaps],
            "evidence": [e.model_dump(mode="json") for e in evidence],
            "max_rounds": 5,  # requests 5, must be capped at 3
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["rounds_executed"] == 3
    assert len(body["ideas"]) >= 1
    for idea in body["ideas"]:
        assert len(idea["evidence_ids"]) >= 1
        assert len(idea["missing_features"]) >= 1


def test_ideas_defeated_with_evidence_are_dropped() -> None:
    evidence = [
        EvidenceItem(
            evidence_id="card_sat_01#c0",
            card_id="card_sat_01",
            quote="Market saturated and already solved by five free tools.",
            source="hackernews",
            url="https://example.com/sat",
        )
    ]
    client = TestClient(create_app())
    resp = client.post(
        "/ideas",
        json={
            "profile": _profile().model_dump(mode="json"),
            "niche_wish": "saturated",
            "evidence": [e.model_dump(mode="json") for e in evidence],
            "max_rounds": 3,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["ideas"]) == 0
    assert len(body["dropped"]) == 1
    assert body["dropped"][0]["surviving"] is False
    assert "saturated" in (body["dropped"][0]["drop_reason"] or "").lower()
