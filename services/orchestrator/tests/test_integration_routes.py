"""Integration tests for M3 Discover/Challenge/WhatIf/Approve and M9->M10 wiring."""

from __future__ import annotations

import socket
import threading
import time

from fastapi.testclient import TestClient

from schemas.models import DimensionScore, EvidenceItem, ScoreRequest
from services.validators.src.scorers import score_idea


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait(srv) -> None:
    deadline = time.time() + 10.0
    while time.time() < deadline:
        if srv.started:
            return
        time.sleep(0.02)
    raise RuntimeError("server did not start")


def test_m9_calls_m10_when_scorer_url_set(monkeypatch) -> None:
    import uvicorn
    from fastapi import FastAPI

    mock_scorer = FastAPI()

    @mock_scorer.post("/score", response_model=DimensionScore)
    def score_endpoint(req: ScoreRequest) -> DimensionScore:
        dim = req.rubric.split("@")[0]
        return DimensionScore(
            dimension=dim,
            score=4.0,
            confidence=0.85,
            evidence_ids=[e.evidence_id for e in req.evidence[:1]],
            reason=f"scored {dim}",
            rubric_version=req.rubric,
            model="m10-test@v1",
        )

    port = _free_port()
    srv = uvicorn.Server(uvicorn.Config(mock_scorer, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=srv.run, daemon=True).start()
    _wait(srv)
    try:
        monkeypatch.setenv("SCORER_URL", f"http://127.0.0.1:{port}")
        ev = [
            EvidenceItem(
                evidence_id="card_1#c0",
                card_id="card_1",
                quote="Students struggle to search lecture videos.",
                source="hackernews",
                url="https://news.ycombinator.com/item?id=1",
            )
        ]
        res = score_idea("idea_custom_live", "Lecture search CLI", ev)
        assert len(res.scores) == 6
        assert res.abstained == []
        assert all(t["fixture"] is False for t in res.trace)
    finally:
        srv.should_exit = True


def test_gateway_ui_has_all_tabs_and_drift_route() -> None:
    from services.agentops.src.main import app as agentops_app
    from services.gateway.src.main import app as gateway_app

    client = TestClient(gateway_app)
    html = client.get("/").text
    assert "Discover Ideas" in html
    assert "Apply What-If" in html
    assert "Challenge" in html
    assert "History" in html

    ops_client = TestClient(agentops_app)
    drift = ops_client.get("/drift").json()
    assert "verdict_distribution" in drift
    assert drift["status"] in {"ok", "partial"}


def test_orchestrator_discover_challenge_whatif_approve(monkeypatch) -> None:
    import uvicorn
    from services.agentops.src.main import app as agentops_app
    from services.analyst.src.main import app as analyst_app
    from services.critic.src.main import app as critic_app
    from services.kb.src.main import app as kb_app
    from services.orchestrator.src import pipeline
    from services.orchestrator.src.main import app as orch_app
    from services.validators.src.main import app as val_app
    from services.verdict.src.main import app as verdict_app

    apps = {
        "kb": kb_app,
        "critic": critic_app,
        "validators": val_app,
        "verdict": verdict_app,
        "agentops": agentops_app,
        "analyst": analyst_app,
    }
    ports = {k: _free_port() for k in apps}
    srvs = []
    for k, a in apps.items():
        s = uvicorn.Server(uvicorn.Config(a, host="127.0.0.1", port=ports[k], log_level="warning"))
        threading.Thread(target=s.run, daemon=True).start()
        _wait(s)
        srvs.append(s)
    try:
        monkeypatch.setattr(pipeline, "KB_URL", f"http://127.0.0.1:{ports['kb']}")
        monkeypatch.setattr(pipeline, "CRITIC_URL", f"http://127.0.0.1:{ports['critic']}")
        monkeypatch.setattr(pipeline, "VALIDATORS_URL", f"http://127.0.0.1:{ports['validators']}")
        monkeypatch.setattr(pipeline, "VERDICT_URL", f"http://127.0.0.1:{ports['verdict']}")
        monkeypatch.setattr(pipeline, "AGENTOPS_URL", f"http://127.0.0.1:{ports['agentops']}")
        monkeypatch.setattr(pipeline, "ANALYST_URL", f"http://127.0.0.1:{ports['analyst']}")

        c = TestClient(orch_app)
        prof = {
            "user_id": "u_test",
            "skills": ["python"],
            "hours_per_week": 10,
            "weeks_available": 12,
            "team_size": 1,
            "compute": "laptop",
            "goal": "portfolio",
            "interests": ["education"],
        }
        disc = c.post("/discover", json={"profile": prof, "niche_wish": "lecture notes", "max_ideas": 2})
        assert disc.status_code == 200
        djson = disc.json()
        assert djson["status"] == "succeeded"
        assert len(djson["ideas"]) >= 1

        apv = c.post("/approve", json={"estimated_usd": 5.0, "limit_usd": 1.0, "approved": False})
        assert apv.status_code == 200
        assert apv.json()["needs_approval"] is True
        assert apv.json()["allowed"] is False

        v_req = {
            "idea_id": "idea_test",
            "version": 1,
            "run_id": "run_test",
            "profile": prof,
            "scores": [
                {"dimension": d, "score": 2.5 if d == "competition" else 3.5, "confidence": 0.85, "evidence_ids": ["card_1#c0"]}
                for d in ("demand_pain", "competition", "differentiation", "feasibility", "risk", "learning")
            ],
            "gates_input": {"sources": 4, "platforms": 3, "estimated_hours": 60},
        }
        wf = c.post("/whatif", json=v_req)
        assert wf.status_code == 200
        assert wf.json()["version"] == 2

        ch = c.post(
            "/challenge",
            json={
                "claim": "Existing tools cover lecture search.",
                "dimension": "competition",
                "cited_evidence_ids": ["card_1#c0"],
                "evidence": [
                    {"evidence_id": "card_1#c0", "card_id": "card_1", "quote": "Existing tools cover lecture search already.", "source": "hn", "url": "https://hn.example"}
                ],
                "verdict_request": v_req,
            },
        )
        assert ch.status_code == 200
        assert ch.json()["check"]["supported"] is True
    finally:
        for s in srvs:
            s.should_exit = True
