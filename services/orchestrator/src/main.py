"""M3 Orchestrator — thin-slice Validate run (state machine lands next)."""

from __future__ import annotations

import threading
import uuid

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from schemas.models import EvidenceItem, Profile, RunResponse, ValidateRequest, VerdictRequest
from services.common.app import make_app
from services.orchestrator.src.pipeline import (
    run_approve_budget,
    run_challenge,
    run_discover,
    run_validate,
    run_whatif_v2,
)

app: FastAPI = make_app("M3 Orchestrator", ready_note="Validate + Discover pipelines active")


class DiscoverInput(BaseModel):
    profile: Profile
    niche_wish: str = ""
    max_ideas: int = Field(default=3, ge=1, le=10)


class ChallengeInput(BaseModel):
    claim: str
    dimension: str = "competition"
    cited_evidence_ids: list[str] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    verdict_request: VerdictRequest


class ApproveInput(BaseModel):
    estimated_usd: float
    limit_usd: float | None = None
    approved: bool = False
    run_id: str = ""

_RUNS: dict[str, dict] = {}
_LOCK = threading.Lock()


@app.post("/validate")
def validate(request: ValidateRequest) -> dict:
    run_id = f"run_{uuid.uuid4().hex[:10]}"
    try:
        result = run_validate(request, run_id)
    except httpx.HTTPError as exc:
        result = {
            "run_id": run_id,
            "status": "failed",
            "verdict": None,
            "fixture": True,
            "message": f"downstream call failed: {exc}",
            "events": [],
        }
    except ValueError as exc:
        result = {
            "run_id": run_id,
            "status": "failed",
            "verdict": None,
            "fixture": True,
            "message": f"contract violation: {exc}",
            "events": [],
        }
    extra_evidence = result.pop("evidence", [])
    extra_gates = result.pop("gates_input", {})
    payload = RunResponse(**result).model_dump(mode="json")
    payload["evidence"] = extra_evidence
    payload["gates_input"] = extra_gates
    with _LOCK:
        _RUNS[run_id] = payload
    return payload


@app.get("/runs/{run_id}")
def get_run(run_id: str) -> dict:
    with _LOCK:
        payload = _RUNS.get(run_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="run not found")
    return payload


@app.get("/runs/{run_id}/events")
def get_events(run_id: str) -> dict:
    with _LOCK:
        payload = _RUNS.get(run_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="run not found")
    return {"run_id": run_id, "events": payload.get("events", [])}


@app.post("/discover")
def discover(request: DiscoverInput) -> dict:
    return run_discover(profile=request.profile, niche_wish=request.niche_wish, max_ideas=request.max_ideas)


@app.post("/challenge")
def challenge(request: ChallengeInput) -> dict:
    return run_challenge(
        claim=request.claim,
        dimension=request.dimension,
        cited_evidence_ids=request.cited_evidence_ids,
        evidence=request.evidence,
        verdict_request=request.verdict_request,
    )


@app.post("/whatif")
def whatif(request: VerdictRequest) -> dict:
    return run_whatif_v2(verdict_request=request)


@app.post("/approve")
def approve(request: ApproveInput) -> dict:
    return run_approve_budget(
        estimated_usd=request.estimated_usd,
        limit_usd=request.limit_usd,
        approved=request.approved,
        run_id=request.run_id,
    )
