"""M8 Idea Generator — Ideator, Gap Analyst and Skeptic debate."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from schemas.models import EvidenceItem, Profile
from services.ideation.src.clients import (
    IdeationRequest,
    IdeationResponse,
    ProposedIdea,
    ServiceClients,
)
from services.ideation.src.debate import HARD_MAX_ROUNDS, _verify_objection, run_ideation_debate
from services.ideation.src.skeptic import challenge_idea


class DebateSingleRequest(BaseModel):
    idea: ProposedIdea
    profile: Profile
    evidence: list[EvidenceItem] = Field(default_factory=list)
    round_num: int = Field(default=1, ge=1, le=HARD_MAX_ROUNDS)


def create_app(*, clients: ServiceClients | None = None) -> FastAPI:
    svc_clients = clients or ServiceClients()
    application = FastAPI(title="M8 Ideation")
    metrics_state = {"runs": 0, "ideas_survived": 0, "ideas_dropped": 0}

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "M8 Ideation"}

    @application.get("/ready")
    def ready() -> dict[str, Any]:
        return {
            "status": "ready",
            "service": "M8 Ideation",
            "max_rounds": HARD_MAX_ROUNDS,
        }

    @application.get("/metrics")
    def metrics() -> dict[str, Any]:
        return {"service": "M8 Ideation", **metrics_state}

    @application.post("/ideas", response_model=IdeationResponse)
    def propose(request: IdeationRequest) -> IdeationResponse:
        metrics_state["runs"] += 1
        result = run_ideation_debate(request, clients=svc_clients)
        metrics_state["ideas_survived"] += len(result.ideas)
        metrics_state["ideas_dropped"] += len(result.dropped)
        return result

    @application.post("/ideas/{idea_id}/debate")
    def debate(idea_id: str, request: DebateSingleRequest) -> dict[str, Any]:
        objections = challenge_idea(
            request.idea,
            profile=request.profile,
            evidence=request.evidence,
            round_num=request.round_num,
        )
        accepted: list[dict[str, Any]] = []
        discarded: list[dict[str, Any]] = []
        for obj in objections:
            supported, reason = _verify_objection(
                svc_clients, obj.claim, obj.cited_evidence_ids, request.evidence
            )
            item = {
                "claim": obj.claim,
                "evidence_ids": obj.cited_evidence_ids,
                "fatal": obj.fatal,
                "reason": reason,
            }
            if supported:
                accepted.append(item)
            else:
                discarded.append(item)
        surviving = not any(item["fatal"] for item in accepted)
        return {
            "idea_id": idea_id,
            "round": request.round_num,
            "surviving": surviving,
            "accepted": accepted,
            "discarded": discarded,
        }

    return application


app: FastAPI = create_app()
