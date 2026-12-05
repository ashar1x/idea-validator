"""M9 validation agents — four scorers, evidence-bound.

Thin slice: reads FIXTURE recordings instead of calling M10. The evidence rule,
schema validation and abstain behaviour are real and are what you defend in the viva.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
import time
from pathlib import Path
from typing import Any

import httpx
from pydantic import ValidationError

from schemas.models import DimensionScore, EvidenceItem, ValidatorResponse

FIXTURE_PATH = Path(
    os.getenv("SCORER_FIXTURE", Path(__file__).resolve().parents[1] / "fixtures" / "recorded_scores.json")
)
_THIN_SLICE_FIXTURE_IDS = {"idea_lecture_notes", "idea_thin_evidence"}

# Four scorers, each owning its rubric. Competition and differentiation share one
# agent because they are judged against the same competitor evidence.
AGENTS: list[tuple[str, list[str]]] = [
    ("demand_pain_scorer", ["demand_pain"]),
    ("competition_differentiation_scorer", ["competition", "differentiation"]),
    ("feasibility_scorer", ["feasibility", "learning"]),
    ("risk_scorer", ["risk"]),
]


def load_fixture(path: Path | None = None) -> dict[str, Any]:
    with open(path or FIXTURE_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def _trace(
    agent: str,
    dimension: str,
    kind: str,
    output: str,
    error: str | None = None,
    *,
    model: str = "fixture-recording@v0",
    latency_ms: int = 0,
    fixture: bool = True,
) -> dict[str, Any]:
    return {
        "agent": agent,
        "kind": kind,
        "tool": "score",
        "input": dimension,
        "output": output,
        "tokens_in": 0,
        "tokens_out": 0,
        "cost_usd": 0.0,
        "latency_ms": latency_ms,
        "model": model,
        "cache_hit": False,
        "error": error,
        "fixture": fixture,
    }


def _score_via_m10(
    scorer_url: str,
    idea: str,
    evidence: list[EvidenceItem],
    allowed: set[str],
) -> ValidatorResponse:
    """Call M10 POST /score in parallel across the four validation agents."""
    ev_payload = [item.model_dump(mode="json") for item in evidence]

    def run_agent(agent: str, dimensions: list[str]) -> tuple[str, list[DimensionScore], list[str], list[dict[str, Any]]]:
        agent_scores: list[DimensionScore] = []
        agent_abstained: list[str] = []
        agent_trace: list[dict[str, Any]] = []
        with httpx.Client(timeout=20.0) as client:
            for dim in dimensions:
                t0 = time.perf_counter()
                try:
                    resp = client.post(
                        f"{scorer_url.rstrip('/')}/score",
                        json={"rubric": f"{dim}@v3", "idea": idea, "evidence": ev_payload},
                    )
                    resp.raise_for_status()
                    score = DimensionScore(**resp.json())
                except (httpx.HTTPError, ValidationError, TypeError, ValueError) as exc:
                    agent_abstained.append(dim)
                    agent_trace.append(
                        _trace(
                            agent,
                            dim,
                            "llm_call",
                            "abstain",
                            f"m10 error: {exc}",
                            model="m10-error",
                            latency_ms=int((time.perf_counter() - t0) * 1000),
                            fixture=False,
                        )
                    )
                    continue
                cited = [ev for ev in score.evidence_ids if ev in allowed]
                if not cited:
                    agent_abstained.append(dim)
                    agent_trace.append(
                        _trace(
                            agent,
                            dim,
                            "decision",
                            "abstain",
                            "no valid evidence id: unsupported claim is not scored",
                            model=score.model or "m10",
                            latency_ms=int((time.perf_counter() - t0) * 1000),
                            fixture=False,
                        )
                    )
                    continue
                score = score.model_copy(update={"evidence_ids": cited})
                agent_scores.append(score)
                agent_trace.append(
                    _trace(
                        agent,
                        dim,
                        "llm_call",
                        f"{dim}={score.score}",
                        model=score.model or "m10",
                        latency_ms=int((time.perf_counter() - t0) * 1000),
                        fixture=False,
                    )
                )
        return agent, agent_scores, agent_abstained, agent_trace

    scores: list[DimensionScore] = []
    abstained: list[str] = []
    trace: list[dict[str, Any]] = []
    agents_used: list[str] = []
    with ThreadPoolExecutor(max_workers=len(AGENTS)) as pool:
        for agent, s_list, a_list, t_list in pool.map(lambda pair: run_agent(pair[0], pair[1]), AGENTS):
            agents_used.append(agent)
            scores.extend(s_list)
            abstained.extend(a_list)
            trace.extend(t_list)

    return ValidatorResponse(scores=scores, agents=agents_used, abstained=abstained, trace=trace)


def score_idea(
    idea_id: str,
    idea: str,
    evidence: list[EvidenceItem],
    fixture: dict[str, Any] | None = None,
) -> ValidatorResponse:
    allowed = {item.evidence_id for item in evidence}
    scorer_url = os.getenv("SCORER_URL", "").strip()
    force_scorer = os.getenv("VALIDATORS_FORCE_SCORER", "") == "1"
    if fixture is None and scorer_url and (force_scorer or idea_id not in _THIN_SLICE_FIXTURE_IDS):
        return _score_via_m10(scorer_url, idea, evidence, allowed)

    data = fixture or load_fixture()
    recorded = data.get("ideas", {}).get(idea_id, {})
    scores: list[DimensionScore] = []
    abstained: list[str] = []
    trace: list[dict[str, Any]] = []
    agents_used: list[str] = []

    for agent, dimensions in AGENTS:
        agents_used.append(agent)
        for dimension in dimensions:
            raw = recorded.get(dimension)
            if raw is None:
                abstained.append(dimension)
                trace.append(_trace(agent, dimension, "llm_call", "abstain", "no recorded response"))
                continue
            try:
                score = DimensionScore(**{**raw, "dimension": raw.get("dimension", dimension)})
            except (ValidationError, TypeError) as exc:
                abstained.append(dimension)
                trace.append(_trace(agent, dimension, "llm_call", "invalid", f"schema error: {exc}"))
                continue

            # Evidence rule: the score must cite evidence that was actually retrieved.
            cited = [ev for ev in score.evidence_ids if ev in allowed]
            if not cited:
                abstained.append(dimension)
                trace.append(
                    _trace(
                        agent,
                        dimension,
                        "decision",
                        "abstain",
                        "no valid evidence id: unsupported claim is not scored",
                    )
                )
                continue

            score = score.model_copy(update={"evidence_ids": cited})
            scores.append(score)
            trace.append(_trace(agent, dimension, "llm_call", f"{dimension}={score.score}"))

    return ValidatorResponse(
        scores=scores,
        agents=agents_used,
        abstained=abstained,
        trace=trace,
    )
