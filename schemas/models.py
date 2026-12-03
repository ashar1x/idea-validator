"""Shared data contracts for every module (joint item J2).

All modules exchange JSON validated against these Pydantic models. Change them
only in a joint, reviewed PR (see docs/decisions/0004-contract-first-schemas.md).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

DIMENSIONS = [
    "demand_pain",
    "competition",
    "differentiation",
    "feasibility",
    "risk",
    "learning",
]

Goal = Literal["startup", "portfolio", "course_project"]
VerdictKind = Literal["GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"]
Stability = Literal["STABLE", "BORDERLINE"]


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Profile(ContractModel):
    user_id: str
    skills: list[str] = Field(default_factory=list)
    hours_per_week: float = 0
    weeks_available: float = 0
    team_size: int = 1
    compute: Literal["laptop", "free_gpu", "paid"] = "laptop"
    goal: Goal = "course_project"
    interests: list[str] = Field(default_factory=list)


class IdeaCard(ContractModel):
    id: str
    name: str
    summary: str = ""
    problem: str = ""
    customer: str = ""
    niche_tags: list[str] = Field(default_factory=list)
    stage: str = "unknown"
    funding_usd: float | None = None
    source: str
    url: str
    published_at: str | None = None
    fetched_at: str | None = None
    text: str = ""


class EvidenceItem(ContractModel):
    evidence_id: str
    card_id: str
    quote: str
    source: str
    url: str
    retrieved_at: str | None = None
    score: float | None = None


class DimensionScore(ContractModel):
    dimension: str
    score: float = Field(ge=0, le=5)
    confidence: float = Field(ge=0, le=1)
    evidence_ids: list[str] = Field(default_factory=list)
    features: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""
    rubric_version: str = ""
    model: str = ""


class ScoreRequest(ContractModel):
    rubric: str
    idea: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    profile: Profile | None = None


class GateInputs(ContractModel):
    """Computed facts used by M11's hard gates."""

    sources: int = 0
    platforms: int = 0
    estimated_hours: float = 0
    risk_blocker: str | None = None
    duplicate_product: str | None = None


class Objection(ContractModel):
    dimension: str
    accepted: bool
    reason: str = ""
    evidence_ids: list[str] = Field(default_factory=list)


class VerdictRequest(ContractModel):
    idea_id: str
    version: int = 1
    run_id: str = ""
    profile: Profile
    scores: list[DimensionScore]
    abstained: list[str] = Field(default_factory=list)
    gates_input: GateInputs = Field(default_factory=GateInputs)
    objections: list[Objection] = Field(default_factory=list)
    config: dict[str, Any] = Field(default_factory=dict)


class GateResults(ContractModel):
    evidence: str = "fail"
    feasibility: str = "fail"
    risk: str = "fail"
    duplicate: str = "fail"


class WhatIfChange(ContractModel):
    change: str
    new_score: float
    new_verdict: str
    stable: bool = True


class Verdict(ContractModel):
    idea_id: str
    version: int
    run_id: str
    verdict: VerdictKind
    stability: Stability
    score: float
    confidence: float
    gates: GateResults
    weights: dict[str, float]
    thresholds: dict[str, float]
    scores: list[DimensionScore]
    weakest_dimension: str | None = None
    what_would_make_go: list[WhatIfChange] = Field(default_factory=list)
    sensitivity: dict[str, int] = Field(default_factory=dict)
    versions: dict[str, str] = Field(default_factory=dict)
    reasons: list[str] = Field(default_factory=list)


class SearchFilters(ContractModel):
    source: str | None = None
    niche: str | None = None
    after: str | None = None
    before: str | None = None


class SearchRequest(ContractModel):
    query: str = ""
    idea_id: str | None = None
    filters: SearchFilters = Field(default_factory=SearchFilters)
    limit: int = 10


class SearchResponse(ContractModel):
    items: list[EvidenceItem] = Field(default_factory=list)
    fixture: bool = False
    note: str = ""


class ValidateRequest(ContractModel):
    idea: str
    idea_id: str = "idea_demo"
    profile: Profile
    estimated_hours: float = 60
    risk_blocker: str | None = None
    duplicate_product: str | None = None
    version: int = 1


class ValidatorRequest(ContractModel):
    idea_id: str
    idea: str
    evidence: list[EvidenceItem] = Field(default_factory=list)


class ValidatorResponse(ContractModel):
    scores: list[DimensionScore] = Field(default_factory=list)
    agents: list[str] = Field(default_factory=list)
    abstained: list[str] = Field(default_factory=list)
    trace: list[dict[str, Any]] = Field(default_factory=list)


class RunResponse(ContractModel):
    run_id: str
    status: str
    verdict: Verdict | None = None
    fixture: bool = False
    message: str = ""
    events: list[dict[str, Any]] = Field(default_factory=list)


class ClaimCheckRequest(ContractModel):
    claim: str
    cited_evidence_ids: list[str] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)


class ClaimCheckResult(ContractModel):
    claim: str
    supported: bool
    cited_evidence_ids: list[str] = Field(default_factory=list)
    missing_evidence_ids: list[str] = Field(default_factory=list)
    overlap: float = 0.0
    flags: list[str] = Field(default_factory=list)
    reason: str = ""


class SanitizeRequest(ContractModel):
    evidence: list[EvidenceItem] = Field(default_factory=list)


class SanitizeResult(ContractModel):
    evidence: list[EvidenceItem] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    removed: int = 0
    is_data: bool = True


class InputRailRequest(ContractModel):
    text: str
    max_chars: int = Field(default=4000, ge=1)


class InputRailResult(ContractModel):
    allowed: bool
    text: str
    flags: list[str] = Field(default_factory=list)
    reason: str = ""


class BudgetRequest(ContractModel):
    estimated_usd: float = Field(ge=0)
    limit_usd: float | None = Field(default=None, ge=0)
    approved: bool = False


class BudgetDecision(ContractModel):
    allowed: bool
    needs_approval: bool
    reason: str = ""


class TraceRecord(ContractModel):
    run_id: str
    step_id: int
    parent_step: int | None = None
    agent: str
    kind: Literal["tool_call", "llm_call", "decision"]
    tool: str = ""
    input: str = ""
    output: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    retries: int = 0
    model: str = ""
    cache_hit: bool = False
    error: str | None = None
    ts: datetime | None = None


# --- M7 Niche and Trend Analyst -------------------------------------------------
# Kept at the end of the file so the M7 and M12 schema additions do not collide.

TrendKind = Literal["rising", "flat", "saturated"]


class NicheGap(ContractModel):
    """A recurring problem in a niche that no retrieved card appears to solve."""

    gap_id: str
    niche_id: str
    statement: str
    evidence_ids: list[str] = Field(default_factory=list)
    demand_count: int = 0
    supply_count: int = 0
    opportunity: float = 0.0
    reason: str = ""


class NicheSummary(ContractModel):
    niche_id: str
    name: str
    card_ids: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    total_cards: int = 0
    trend: TrendKind = "flat"
    slope_per_month: float = 0.0
    monthly_counts: dict[str, int] = Field(default_factory=dict)


class NicheAnalysisRequest(ContractModel):
    cards: list[IdeaCard] = Field(default_factory=list)


class NicheAnalysisResponse(ContractModel):
    niches: list[NicheSummary] = Field(default_factory=list)
    gaps: list[NicheGap] = Field(default_factory=list)
    fixture: bool = False
    note: str = ""
    config_version: str = ""
