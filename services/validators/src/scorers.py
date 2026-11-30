"""M9 validation agents — four scorers, evidence-bound.

Thin slice: reads FIXTURE recordings instead of calling M10. The evidence rule,
schema validation and abstain behaviour are real and are what you defend in the viva.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from schemas.models import DimensionScore, EvidenceItem, ValidatorResponse

FIXTURE_PATH = Path(
    os.getenv("SCORER_FIXTURE", Path(__file__).resolve().parents[1] / "fixtures" / "recorded_scores.json")
)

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


def _trace(agent: str, dimension: str, kind: str, output: str, error: str | None = None) -> dict[str, Any]:
    return {
        "agent": agent,
        "kind": kind,
        "tool": "score",
        "input": dimension,
        "output": output,
        "tokens_in": 0,
        "tokens_out": 0,
        "cost_usd": 0.0,
        "latency_ms": 0,
        "model": "fixture-recording@v0",
        "cache_hit": False,
        "error": error,
        "fixture": True,
    }


def score_idea(
    idea_id: str,
    idea: str,
    evidence: list[EvidenceItem],
    fixture: dict[str, Any] | None = None,
) -> ValidatorResponse:
    data = fixture or load_fixture()
    allowed = {item.evidence_id for item in evidence}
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
