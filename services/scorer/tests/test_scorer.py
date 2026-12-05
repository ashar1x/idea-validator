"""Unit and behaviour tests for M10 Scoring Model (retry once -> logged fallback)."""

from __future__ import annotations

import json
import logging

from fastapi.testclient import TestClient

from schemas.models import EvidenceItem, Profile, ScoreRequest
from services.scorer.src.main import create_app


def _evidence() -> list[EvidenceItem]:
    return [
        EvidenceItem(
            evidence_id="card_8f21#c0",
            card_id="card_8f21",
            quote="Slow CSV export complaints from analytics users.",
            source="hackernews",
            url="https://news.ycombinator.com/item?id=800021",
        ),
        EvidenceItem(
            evidence_id="card_77a1#c0",
            card_id="card_77a1",
            quote="Offline mode missing in note apps.",
            source="reddit",
            url="https://reddit.com/r/productivity/77a1",
        ),
    ]


def test_scorer_happy_path_validates_against_dimension_score() -> None:
    client = TestClient(create_app())
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200

    res = client.post(
        "/score",
        json=ScoreRequest(
            rubric="demand_pain@v3",
            idea="Fast offline CSV exporter for students",
            evidence=_evidence(),
            profile=Profile(user_id="u_1", skills=["python"], hours_per_week=10, weeks_available=12),
        ).model_dump(mode="json"),
    )
    assert res.status_code == 200
    assert res.headers["X-Scorer-Fallback"] == "false"
    assert res.headers["X-Scorer-Retries"] == "0"
    body = res.json()
    assert body["dimension"] == "demand_pain"
    assert body["rubric_version"] == "demand_pain@v3"
    assert 0 <= body["score"] <= 5
    assert set(body["evidence_ids"]).issubset({"card_8f21#c0", "card_77a1#c0"})


def test_invalid_json_triggers_single_retry_then_succeeds() -> None:
    calls = {"primary": 0}

    def flaky_primary(req, _rubric, _features, rubric_ver):
        calls["primary"] += 1
        if calls["primary"] == 1:
            return "{not valid json"
        return json.dumps(
            {
                "dimension": "demand_pain",
                "score": 3.5,
                "confidence": 0.75,
                "evidence_ids": [req.evidence[0].evidence_id],
                "reason": "Recovered on retry.",
                "rubric_version": rubric_ver,
                "model": "qwen2.5-1.5b-lora@v2",
            }
        )

    client = TestClient(create_app(primary_fn=flaky_primary))
    res = client.post(
        "/score",
        json=ScoreRequest(
            rubric="demand_pain@v3",
            idea="CSV exporter",
            evidence=_evidence(),
        ).model_dump(mode="json"),
    )
    assert res.status_code == 200
    assert calls["primary"] == 2
    assert res.headers["X-Scorer-Retries"] == "1"
    assert res.headers["X-Scorer-Fallback"] == "false"


def test_persistent_invalid_output_or_fabricated_id_logs_hosted_fallback(caplog) -> None:
    calls = {"primary": 0, "hosted": 0}

    def bad_primary(_req, _rubric, _features, rubric_ver):
        calls["primary"] += 1
        if calls["primary"] == 1:
            return "not-json"
        # Fabricated evidence id on retry must also fail validation
        return json.dumps(
            {
                "dimension": "demand_pain",
                "score": 4.5,
                "confidence": 0.9,
                "evidence_ids": ["fabricated#c99"],
                "reason": "Hallucinated citation.",
                "rubric_version": rubric_ver,
                "model": "qwen2.5-1.5b-lora@v2",
            }
        )

    def hosted(req, _rubric, _features, rubric_ver):
        calls["hosted"] += 1
        return json.dumps(
            {
                "dimension": "demand_pain",
                "score": 3.0,
                "confidence": 0.7,
                "evidence_ids": [req.evidence[0].evidence_id],
                "reason": "Hosted model fallback citing retrieved evidence.",
                "rubric_version": rubric_ver,
                "model": "hosted-fallback@v1",
            }
        )

    client = TestClient(create_app(primary_fn=bad_primary, hosted_fn=hosted))
    with caplog.at_level(logging.WARNING, logger="scorer.m10"):
        res = client.post(
            "/score",
            json=ScoreRequest(
                rubric="demand_pain@v3",
                idea="CSV exporter",
                evidence=_evidence(),
            ).model_dump(mode="json"),
        )
    assert res.status_code == 200
    assert calls["primary"] == 2  # initial + 1 retry
    assert calls["hosted"] == 1
    assert res.headers["X-Scorer-Retries"] == "1"
    assert res.headers["X-Scorer-Fallback"] == "true"
    assert res.json()["model"] == "hosted-fallback@v1"
    assert any("falling back to hosted model" in rec.message for rec in caplog.records)

    metrics = client.get("/metrics").json()
    assert metrics["retries"] == 1
    assert metrics["fallbacks"] == 1
