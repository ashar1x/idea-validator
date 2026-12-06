"""Contracts and downstream HTTP clients (M6 KB, M7 Analyst, M12 Critic, M13 AgentOps)."""

from __future__ import annotations

import os
from typing import Any

import httpx
from pydantic import BaseModel, Field

from schemas.models import (
    ClaimCheckRequest,
    ClaimCheckResult,
    EvidenceItem,
    NicheGap,
    Profile,
    SearchRequest,
    SearchResponse,
    TraceRecord,
)


class ProposedIdea(BaseModel):
    idea_id: str
    title: str
    pitch: str
    niche_id: str
    target_customer: str
    estimated_hours: float
    skills_used: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    complaints: list[str] = Field(default_factory=list)
    missing_features: list[str] = Field(default_factory=list)
    surviving: bool = True
    drop_reason: str | None = None
    objections_accepted: list[dict[str, Any]] = Field(default_factory=list)
    objections_discarded: list[dict[str, Any]] = Field(default_factory=list)


class IdeationRequest(BaseModel):
    profile: Profile
    niche_wish: str = ""
    gaps: list[NicheGap] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    max_rounds: int = Field(default=3, ge=1, le=5)
    max_ideas: int = Field(default=4, ge=1, le=10)
    run_id: str = ""


class DebateRoundSummary(BaseModel):
    round: int
    proposed: int
    objections_raised: int
    objections_accepted: int
    objections_discarded: int
    dropped_ids: list[str] = Field(default_factory=list)


class IdeationResponse(BaseModel):
    run_id: str
    rounds_executed: int
    ideas: list[ProposedIdea] = Field(default_factory=list)
    dropped: list[ProposedIdea] = Field(default_factory=list)
    debate_log: list[DebateRoundSummary] = Field(default_factory=list)
    trace: list[dict[str, Any]] = Field(default_factory=list)


class ServiceClients:
    """Thin HTTP clients with safe defaults and dependency injection for tests."""

    def __init__(
        self,
        *,
        kb_client: Any = None,
        analyst_client: Any = None,
        critic_client: Any = None,
        agentops_client: Any = None,
    ) -> None:
        self.kb_url = (os.getenv("KB_URL") or "http://kb:8000").rstrip("/")
        self.analyst_url = (os.getenv("ANALYST_URL") or "http://analyst:8000").rstrip("/")
        self.critic_url = (os.getenv("CRITIC_URL") or "http://critic:8000").rstrip("/")
        self.agentops_url = (os.getenv("AGENTOPS_URL") or "http://agentops:8000").rstrip("/")
        self._kb_client = kb_client
        self._analyst_client = analyst_client
        self._critic_client = critic_client
        self._agentops_client = agentops_client

    def search_kb(self, query: str, limit: int = 8) -> list[EvidenceItem]:
        req = SearchRequest(query=query, limit=limit).model_dump(mode="json")
        if self._kb_client is not None:
            resp = self._kb_client.post("/search", json=req)
        else:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(f"{self.kb_url}/search", json=req)
        resp.raise_for_status()
        return SearchResponse(**resp.json()).items

    def fetch_gaps(self) -> list[NicheGap]:
        if self._analyst_client is not None:
            resp = self._analyst_client.get("/niches")
        else:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(f"{self.analyst_url}/niches")
        resp.raise_for_status()
        return [NicheGap(**g) for g in resp.json().get("gaps", [])]

    def check_claim(
        self, claim: str, cited_evidence_ids: list[str], evidence: list[EvidenceItem]
    ) -> ClaimCheckResult:
        req = ClaimCheckRequest(
            claim=claim,
            cited_evidence_ids=cited_evidence_ids,
            evidence=evidence,
        ).model_dump(mode="json")
        if self._critic_client is not None:
            resp = self._critic_client.post("/check", json=req)
        else:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(f"{self.critic_url}/check", json=req)
        resp.raise_for_status()
        return ClaimCheckResult(**resp.json())

    def write_trace(self, record: TraceRecord) -> None:
        try:
            payload = record.model_dump(mode="json")
            if self._agentops_client is not None:
                self._agentops_client.post("/trace", json=payload)
            else:
                with httpx.Client(timeout=3.0) as client:
                    client.post(f"{self.agentops_url}/trace", json=payload)
        except Exception:
            pass
