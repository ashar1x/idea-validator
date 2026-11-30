"""M9 scorer tests — the evidence rule and abstain behaviour, using FIXTURE recordings.

These tests do not call any model. They prove the guard rails:
  * every dimension comes back scored and schema-valid,
  * a claim with no evidence id abstains instead of being scored,
  * malformed model output abstains instead of crashing the run.
"""

from __future__ import annotations

import json
from pathlib import Path

from schemas.models import EvidenceItem
from services.validators.src.scorers import AGENTS, load_fixture, score_idea

KB_FIXTURE = Path(__file__).resolve().parents[2] / "kb" / "fixtures" / "evidence.json"


def fixture_evidence(idea_id: str = "idea_lecture_notes") -> list[EvidenceItem]:
    with open(KB_FIXTURE, encoding="utf-8") as fh:
        data = json.load(fh)
    return [EvidenceItem(**item) for item in data["ideas"][idea_id]["items"]]


def test_all_six_dimensions_scored_from_fixture():
    response = score_idea("idea_lecture_notes", "demo idea", fixture_evidence())
    dimensions = {score.dimension for score in response.scores}
    assert dimensions == {
        "demand_pain",
        "competition",
        "differentiation",
        "feasibility",
        "risk",
        "learning",
    }
    assert response.abstained == []
    assert all(score.evidence_ids for score in response.scores)


def test_four_scorers_run():
    response = score_idea("idea_lecture_notes", "demo idea", fixture_evidence())
    assert len(response.agents) == len(AGENTS) == 4


def test_claim_without_evidence_abstains():
    data = load_fixture()
    response = score_idea(
        "idea_no_evidence",
        "unsupported claim",
        fixture_evidence(),
        fixture=data,
    )
    assert "demand_pain" in response.abstained
    assert all(score.dimension != "demand_pain" for score in response.scores)


def test_malformed_model_output_abstains_without_crashing():
    data = load_fixture()
    response = score_idea(
        "idea_invalid_json",
        "malformed output",
        fixture_evidence(),
        fixture=data,
    )
    assert "demand_pain" in response.abstained
    assert response.trace
    assert any(record.get("error") for record in response.trace)


def test_evidence_ids_outside_retrieval_are_dropped():
    data = load_fixture()
    recorded = dict(data)
    recorded["ideas"] = {
        "idea_foreign_ids": {
            "demand_pain": {
                "score": 4.0,
                "confidence": 0.9,
                "evidence_ids": ["card_not_retrieved#c0"],
                "reason": "cites evidence that was never retrieved",
            }
        }
    }
    response = score_idea(
        "idea_foreign_ids",
        "foreign evidence",
        fixture_evidence(),
        fixture=recorded,
    )
    assert "demand_pain" in response.abstained
    assert response.scores == []
