"""Tests wiring M8 Skeptic objections through real M12 Critic /check."""

from __future__ import annotations

from fastapi.testclient import TestClient

from schemas.models import EvidenceItem, Profile
from services.critic.src.main import app as critic_app
from services.ideation.src.clients import ProposedIdea, ServiceClients
from services.ideation.src.main import create_app as create_ideation_app


def test_critic_rejects_unsupported_objections_and_accepts_grounded_ones() -> None:
    critic_client = TestClient(critic_app)
    clients = ServiceClients(critic_client=critic_client)
    ideation_client = TestClient(create_ideation_app(clients=clients))

    evidence = [
        EvidenceItem(
            evidence_id="card_dup_1#c0",
            card_id="card_dup_1",
            quote="This niche is saturated and already solved by existing products.",
            source="github",
            url="https://github.com/example/dup",
        )
    ]
    profile = Profile(user_id="u_c", skills=["python"], hours_per_week=10, weeks_available=12)

    # Supported fatal objection -> dropped by Critic-verified Skeptic
    supported_idea = ProposedIdea(
        idea_id="idea_sat",
        title="Duplicate App",
        pitch="Another clone",
        niche_id="devtools",
        target_customer="devs",
        estimated_hours=40,
        evidence_ids=["card_dup_1#c0"],
    )
    res1 = ideation_client.post(
        "/ideas/idea_sat/debate",
        json={
            "idea": supported_idea.model_dump(mode="json"),
            "profile": profile.model_dump(mode="json"),
            "evidence": [e.model_dump(mode="json") for e in evidence],
            "round_num": 1,
        },
    )
    assert res1.status_code == 200
    assert res1.json()["surviving"] is False
    assert len(res1.json()["accepted"]) == 1

    # Fabricated/unretrieved evidence id -> Critic discards objection, idea survives
    ungrounded_idea = ProposedIdea(
        idea_id="idea_over_cap",
        title="Big App",
        pitch="Huge build",
        niche_id="devtools",
        target_customer="devs",
        estimated_hours=500,  # triggers capacity objection citing unretrieved id
        evidence_ids=["not_in_kb#c9"],
    )
    res2 = ideation_client.post(
        "/ideas/idea_over_cap/debate",
        json={
            "idea": ungrounded_idea.model_dump(mode="json"),
            "profile": profile.model_dump(mode="json"),
            "evidence": [e.model_dump(mode="json") for e in evidence],
            "round_num": 1,
        },
    )
    assert res2.status_code == 200
    assert len(res2.json()["discarded"]) >= 1
