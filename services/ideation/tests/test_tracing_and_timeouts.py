"""M13 trace recording and downstream timeout resilience tests for M8."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from schemas.models import EvidenceItem, Profile, SearchRequest, SearchResponse
from services.agentops.src.main import app as agentops_app
from services.analyst.src.main import app as analyst_app
from services.critic.src.main import app as critic_app
from services.ideation.src.clients import ServiceClients
from services.ideation.src.main import create_app as create_ideation_app


def _mock_kb_client() -> TestClient:
    kb = FastAPI()

    @kb.post("/search", response_model=SearchResponse)
    def search(_req: SearchRequest) -> SearchResponse:
        return SearchResponse(
            items=[
                EvidenceItem(
                    evidence_id="card_edu_1#c0",
                    card_id="card_edu_1",
                    quote="Students cannot search lecture recordings by topic before exams.",
                    source="reddit",
                    url="https://reddit.com/r/college/1",
                )
            ],
            fixture=False,
        )

    return TestClient(kb)


def test_ideation_writes_debate_trace_to_m13(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("services.agentops.src.main.TRACE_DIR", tmp_path)
    clients = ServiceClients(
        kb_client=_mock_kb_client(),
        analyst_client=TestClient(analyst_app),
        critic_client=TestClient(critic_app),
        agentops_client=TestClient(agentops_app),
    )
    ideation_client = TestClient(create_ideation_app(clients=clients))

    profile = Profile(
        user_id="u_trace",
        skills=["python", "react"],
        hours_per_week=10,
        weeks_available=12,
        interests=["education"],
    )
    res = ideation_client.post(
        "/ideas",
        json={
            "profile": profile.model_dump(mode="json"),
            "niche_wish": "education",
            "max_rounds": 3,
            "run_id": "run_ideate_01",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["run_id"] == "run_ideate_01"
    assert len(body["ideas"]) >= 1
    assert len(body["trace"]) >= 4

    stored = TestClient(agentops_app).get("/runs/run_ideate_01/trace").json()["records"]
    assert len(stored) == len(body["trace"])
    agents = {r["agent"] for r in stored}
    assert {"ideator", "gap_analyst", "skeptic"}.issubset(agents)


def test_ideation_resilient_when_downstream_errors() -> None:
    broken_kb = FastAPI()

    @broken_kb.post("/search")
    def fail_search() -> None:
        raise TimeoutError("kb timeout")

    clients = ServiceClients(kb_client=TestClient(broken_kb, raise_server_exceptions=False))
    ideation_client = TestClient(create_ideation_app(clients=clients))

    res = ideation_client.post(
        "/ideas",
        json={
            "profile": Profile(user_id="u_err", skills=["python"]).model_dump(mode="json"),
            "niche_wish": "devtools",
            "evidence": [
                {
                    "evidence_id": "card_fb#c0",
                    "card_id": "card_fb",
                    "quote": "Offline fallback evidence quote for tooling pain.",
                    "source": "github",
                    "url": "https://github.com/example/fb",
                }
            ],
        },
    )
    assert res.status_code == 200
    assert len(res.json()["ideas"]) == 1
