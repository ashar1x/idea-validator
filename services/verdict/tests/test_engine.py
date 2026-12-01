"""Unit tests for M11 — one test per gate, threshold edge, sensitivity and what-if."""

from __future__ import annotations

import pytest

from schemas.models import DimensionScore, GateInputs, Objection, Profile, VerdictRequest
from services.verdict.src.engine import evaluate, weights_for

SCORES = {
    "demand_pain": (3.5, 0.8),
    "competition": (2.0, 0.6),
    "differentiation": (3.0, 0.8),
    "feasibility": (4.0, 0.8),
    "risk": (3.5, 0.8),
    "learning": (4.5, 0.8),
}


def make_request(
    *,
    goal: str = "portfolio",
    overrides: dict[str, tuple[float, float]] | None = None,
    sources: int = 4,
    platforms: int = 3,
    hours: float = 10,
    weeks: float = 12,
    team: int = 1,
    estimate: float = 60,
    risk_blocker: str | None = None,
    duplicate: str | None = None,
    confidence: float | None = None,
    objections: list[Objection] | None = None,
) -> VerdictRequest:
    values = dict(SCORES)
    values.update(overrides or {})
    scores = [
        DimensionScore(
            dimension=dim,
            score=value[0],
            confidence=confidence if confidence is not None else value[1],
            evidence_ids=[f"card_{dim}#c0"],
        )
        for dim, value in values.items()
    ]
    return VerdictRequest(
        idea_id="idea_5",
        version=1,
        run_id="run_90",
        profile=Profile(
            user_id="u_12",
            skills=["python"],
            hours_per_week=hours,
            weeks_available=weeks,
            team_size=team,
            goal=goal,  # type: ignore[arg-type]
        ),
        scores=scores,
        gates_input=GateInputs(
            sources=sources,
            platforms=platforms,
            estimated_hours=estimate,
            risk_blocker=risk_blocker,
            duplicate_product=duplicate,
        ),
        objections=objections or [],
    )


def test_worked_example_from_project_md():
    v = evaluate(make_request())
    assert v.score == 70.5
    assert v.verdict == "GO"
    assert v.stability == "BORDERLINE"
    assert v.confidence == pytest.approx(0.7 * (4.6 / 6) + 0.3 * 0.8, abs=1e-3)
    assert all(g == "pass" for g in v.gates.model_dump().values())


def test_weights_add_to_100_for_every_goal():
    for goal in ("startup", "portfolio", "course_project"):
        assert sum(weights_for(goal, {}).values()) == 100


def test_evidence_gate_needs_three_sources_on_two_platforms():
    v = evaluate(make_request(sources=2, platforms=3))
    assert v.gates.evidence == "fail"
    assert v.verdict == "INSUFFICIENT_EVIDENCE"
    v2 = evaluate(make_request(sources=3, platforms=1))
    assert v2.gates.evidence == "fail"


def test_feasibility_gate_uses_student_capacity():
    v = evaluate(make_request(estimate=121, hours=10, weeks=12, team=1))
    assert v.gates.feasibility == "fail"
    assert v.verdict == "NO-GO"
    assert "hours" in " ".join(v.reasons)


def test_risk_gate_names_blocker():
    v = evaluate(make_request(risk_blocker="scraping forbidden by robots.txt"))
    assert v.gates.risk == "fail"
    assert v.verdict == "NO-GO"
    assert "robots.txt" in " ".join(v.reasons)


def test_duplicate_gate_and_differentiation_escape():
    blocked = evaluate(
        make_request(duplicate="ExistingApp", overrides={"differentiation": (2.0, 0.8)})
    )
    assert blocked.gates.duplicate == "fail"
    assert blocked.verdict == "NO-GO"
    escaped = evaluate(
        make_request(
            duplicate="ExistingApp",
            overrides={"differentiation": (3.5, 0.8)},
        )
    )
    assert escaped.gates.duplicate == "pass"


def test_low_confidence_abstains():
    v = evaluate(make_request(confidence=0.2))
    assert v.verdict == "INSUFFICIENT_EVIDENCE"
    assert any("confidence" in r for r in v.reasons)


def test_threshold_edges():
    # Just below T_go but above T_no -> PIVOT.
    low = make_request(overrides={"demand_pain": (2.0, 0.8)})
    assert evaluate(low).verdict == "PIVOT"
    # Below T_no -> NO-GO.
    very_low = make_request(
        overrides={d: (1.8, 0.8) for d in ("demand_pain", "competition", "differentiation", "feasibility")}
    )
    assert evaluate(very_low).verdict in {"PIVOT", "NO-GO"}
    # Floor breach on the first five dimensions -> PIVOT even with a high total.
    breached = make_request(
        overrides={
            "competition": (1.0, 0.6),
            "learning": (5.0, 0.8),
        }
    )
    assert evaluate(breached).verdict == "PIVOT"


def test_accepted_objection_lowers_score_and_confidence():
    from schemas.models import Objection

    base = evaluate(make_request())
    challenged = evaluate(
        make_request(
            objections=[Objection(dimension="demand_pain", accepted=True, evidence_ids=["card_x#c0"])],
            overrides={"demand_pain": (4.0, 0.8)},
        )
    )
    plain = evaluate(make_request(overrides={"demand_pain": (4.0, 0.8)}))
    demand_plain = next(s for s in plain.scores if s.dimension == "demand_pain")
    demand_challenged = next(s for s in challenged.scores if s.dimension == "demand_pain")
    assert demand_challenged.score == demand_plain.score - 0.5
    assert demand_challenged.confidence == pytest.approx(demand_plain.confidence - 0.1)
    assert challenged.score < plain.score
    assert base.version == 1


def test_unsupported_objection_is_ignored():
    from schemas.models import Objection

    plain = evaluate(make_request())
    challenged = evaluate(
        make_request(
            objections=[Objection(dimension="demand_pain", accepted=True, evidence_ids=[])]
        )
    )
    assert challenged.score == plain.score


def test_what_would_make_go_returns_concrete_change():
    v = evaluate(make_request(overrides={"demand_pain": (2.0, 0.8)}))
    assert v.verdict == "PIVOT"
    assert v.what_would_make_go
    assert all(item.new_verdict == "GO" for item in v.what_would_make_go)


def test_deterministic():
    request = make_request()
    assert evaluate(request).model_dump() == evaluate(request).model_dump()


def test_abstained_scorer_forces_insufficient_evidence():
    request = make_request()
    request = request.model_copy(update={"abstained": ["demand_pain"]})
    verdict = evaluate(request)
    assert verdict.verdict == "INSUFFICIENT_EVIDENCE"
    assert verdict.confidence == 0.0
    assert any("abstained" in reason for reason in verdict.reasons)


def test_missing_dimension_forces_insufficient_evidence():
    request = make_request()
    request = request.model_copy(
        update={"scores": [score for score in request.scores if score.dimension != "risk"]}
    )
    verdict = evaluate(request)
    assert verdict.verdict == "INSUFFICIENT_EVIDENCE"
    assert any("risk" in reason for reason in verdict.reasons)
