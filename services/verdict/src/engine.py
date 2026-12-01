"""M11 Verdict Engine — deterministic, unit-tested, no LLM.

Gates first, then weighted score, confidence, thresholds and sensitivity.
Every rule is driven by the config dict (a ConfigMap in Kubernetes).
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from schemas.models import (
    DIMENSIONS,
    DimensionScore,
    GateInputs,
    GateResults,
    Objection,
    Profile,
    Stability,
    Verdict,
    VerdictKind,
    VerdictRequest,
    WhatIfChange,
)

ENGINE_VERSION = "m11@v1"

DEFAULT_CONFIG: dict[str, Any] = {
    "engine_version": ENGINE_VERSION,
    "rubrics_version": "r5",
    "profile_weights_version": "w1",
    "weights_preset": {
        "startup": {
            "demand_pain": 25,
            "competition": 20,
            "differentiation": 20,
            "feasibility": 15,
            "risk": 15,
            "learning": 5,
        },
        "portfolio": {
            "demand_pain": 15,
            "competition": 15,
            "differentiation": 15,
            "feasibility": 25,
            "risk": 10,
            "learning": 20,
        },
        "course_project": {
            "demand_pain": 10,
            "competition": 10,
            "differentiation": 15,
            "feasibility": 35,
            "risk": 10,
            "learning": 20,
        },
    },
    "thresholds": {"T_go": 70, "T_no": 50, "floor": 1.5},
    "confidence": {
        "mean_weight": 0.7,
        "sources_weight": 0.3,
        "sources_cap": 5,
        "abstain_below": 0.5,
    },
    "gates": {
        "evidence_min_sources": 3,
        "evidence_min_platforms": 2,
        "duplicate_differentiation_escape": 3,
    },
    "sensitivity": {"weight_delta_fraction": 0.2, "weakest_score_delta": 1},
    "challenge": {
        "max_score_drop_total": 1.0,
        "score_drop_per_objection": 0.5,
        "confidence_drop_per_objection": 0.1,
    },
}

GATE_DIMENSIONS = DIMENSIONS[:5]


def _merge_config(overrides: dict[str, Any] | None) -> dict[str, Any]:
    cfg = deepcopy(DEFAULT_CONFIG)
    for key, value in (overrides or {}).items():
        if isinstance(value, dict) and isinstance(cfg.get(key), dict):
            cfg[key].update(value)
        else:
            cfg[key] = value
    return cfg


def weights_for(goal: str, cfg: dict[str, Any]) -> dict[str, float]:
    presets = cfg.get("weights_preset", DEFAULT_CONFIG["weights_preset"])
    return dict(presets.get(goal, presets["course_project"]))


def score_map(scores: list[DimensionScore]) -> dict[str, DimensionScore]:
    result = {s.dimension: s for s in scores}
    missing = [d for d in DIMENSIONS if d not in result]
    if missing:
        raise ValueError(f"missing dimension scores: {', '.join(missing)}")
    return result


def apply_challenges(
    scores: list[DimensionScore],
    objections: list[Objection],
    cfg: dict[str, Any],
) -> list[DimensionScore]:
    """Accepted, evidence-backed objections lower the matching score and confidence."""
    rules = cfg["challenge"]
    drops: dict[str, float] = {}
    for obj in objections:
        if obj.accepted and obj.evidence_ids:
            drops[obj.dimension] = drops.get(obj.dimension, 0.0) + rules["score_drop_per_objection"]
    updated: list[DimensionScore] = []
    for score in scores:
        drop = min(drops.get(score.dimension, 0.0), rules["max_score_drop_total"])
        if drop == 0:
            updated.append(score.model_copy(deep=True))
            continue
        updated.append(
            score.model_copy(
                update={
                    "score": max(0.0, score.score - drop),
                    "confidence": max(
                        0.0,
                        score.confidence
                        - rules["confidence_drop_per_objection"] * (drop / rules["score_drop_per_objection"]),
                    ),
                },
                deep=True,
            )
        )
    return updated


def evaluate_gates(
    scores: list[DimensionScore], gates: GateInputs, profile: Profile, cfg: dict[str, Any]
) -> tuple[GateResults, list[str]]:
    rules = cfg["gates"]
    by_dim = {s.dimension: s for s in scores}
    reasons: list[str] = []

    evidence_ok = gates.sources >= rules["evidence_min_sources"] and gates.platforms >= rules["evidence_min_platforms"]
    if evidence_ok:
        reasons.append(f"evidence gate: {gates.sources} sources on {gates.platforms} platforms")
    else:
        reasons.append(
            f"evidence gate failed: {gates.sources} sources / {gates.platforms} platforms "
            f"(need {rules['evidence_min_sources']} / {rules['evidence_min_platforms']})"
        )

    capacity = profile.hours_per_week * profile.weeks_available * profile.team_size
    feasibility_ok = 0 < gates.estimated_hours <= capacity
    if feasibility_ok:
        reasons.append(f"feasibility gate: {gates.estimated_hours:g}h estimate fits {capacity:g}h available")
    else:
        gap = gates.estimated_hours - capacity
        reasons.append(
            f"feasibility gate failed: estimate {gates.estimated_hours:g}h exceeds "
            f"{capacity:g} available hours by {gap:g}h"
        )

    risk_ok = gates.risk_blocker is None
    differentiation = by_dim.get("differentiation")
    duplicate_ok = gates.duplicate_product is None or (
        differentiation is not None
        and differentiation.score >= rules["duplicate_differentiation_escape"]
    )
    if not risk_ok:
        reasons.append(f"risk gate failed: {gates.risk_blocker}")
    if not duplicate_ok:
        reasons.append(f"duplicate gate failed: same core features as {gates.duplicate_product}")

    return (
        GateResults(
            evidence="pass" if evidence_ok else "fail",
            feasibility="pass" if feasibility_ok else "fail",
            risk="pass" if risk_ok else "fail",
            duplicate="pass" if duplicate_ok else "fail",
        ),
        reasons,
    )


def weighted_score(scores: list[DimensionScore], weights: dict[str, float]) -> float:
    by_dim = score_map(scores)
    total = sum(weights[d] * by_dim[d].score for d in DIMENSIONS)
    return round(total / 5.0, 4)  # weights sum to 100, scores are 0..5 -> 0..100


def overall_confidence(scores: list[DimensionScore], sources: int, cfg: dict[str, Any]) -> float:
    conf = cfg["confidence"]
    mean_conf = sum(s.confidence for s in scores) / len(scores)
    source_term = min(1.0, sources / conf["sources_cap"])
    return round(conf["mean_weight"] * mean_conf + conf["sources_weight"] * source_term, 4)


def classify(score: float, floors_ok: bool, cfg: dict[str, Any]) -> VerdictKind:
    t = cfg["thresholds"]
    if score >= t["T_go"] and floors_ok:
        return "GO"
    if score >= t["T_no"] or not floors_ok:
        return "PIVOT"
    return "NO-GO"


def _floor_ok(scores: list[DimensionScore], cfg: dict[str, Any]) -> bool:
    floor = cfg["thresholds"]["floor"]
    by_dim = score_map(scores)
    return all(by_dim[d].score >= floor for d in GATE_DIMENSIONS)


def _shift_weight(weights: dict[str, float], dimension: str, fraction: float) -> dict[str, float]:
    """Move one weight by +/- fraction of itself; share the difference over the others."""
    new = dict(weights)
    delta = new[dimension] * fraction
    new[dimension] = round(new[dimension] + delta, 4)
    others = [d for d in DIMENSIONS if d != dimension]
    old_others_total = sum(weights[d] for d in others)
    for d in others:
        share = (-delta) * (weights[d] / old_others_total) if old_others_total else 0.0
        new[d] = round(new[d] + share, 4)
    return new


def _sensitivity_runs(request: VerdictRequest, cfg: dict[str, Any], scores: list[DimensionScore]) -> dict[str, Any]:
    fraction = cfg["sensitivity"]["weight_delta_fraction"]
    step = cfg["sensitivity"]["weakest_score_delta"]
    base_weights = weights_for(request.profile.goal, cfg)
    by_dim = score_map(scores)
    weakest = min(DIMENSIONS, key=lambda d: by_dim[d].confidence)
    floors_ok = _floor_ok(scores, cfg)
    verdicts: list[tuple[str, str]] = []

    for dimension in DIMENSIONS:
        for sign in (1, -1):
            trial_weights = _shift_weight(base_weights, dimension, sign * fraction)
            score = weighted_score(scores, trial_weights)
            verdicts.append((f"{dimension} weight {sign:+d}%", classify(score, floors_ok, cfg)))

    for sign in (1, -1):
        trial_scores = [
            s.model_copy(update={"score": max(0.0, min(5.0, s.score + sign * step))}, deep=True)
            if s.dimension == weakest
            else s
            for s in scores
        ]
        verdicts.append(
            (
                f"weakest score ({weakest}) {sign:+d}",
                classify(weighted_score(trial_scores, base_weights), _floor_ok(trial_scores, cfg), cfg),
            )
        )

    initial = classify(weighted_score(scores, base_weights), floors_ok, cfg)
    flipped = [label for label, verdict in verdicts if verdict != initial]
    return {
        "runs": len(verdicts),
        "flipped": len(flipped),
        "flipped_by": flipped,
        "initial": initial,
    }


def _what_would_make_go(request: VerdictRequest, cfg: dict[str, Any], scores: list[DimensionScore]) -> list[WhatIfChange]:
    if classify(weighted_score(scores, weights_for(request.profile.goal, cfg)), _floor_ok(scores, cfg), cfg) == "GO":
        return []
    suggestions: list[tuple[float, str, WhatIfChange]] = []
    for dimension in DIMENSIONS:
        current = score_map(scores)[dimension].score
        for step in range(1, int((5 - current) * 4) + 1):
            delta = step / 4
            trial = [
                s.model_copy(update={"score": round(min(5.0, s.score + delta), 4)}, deep=True)
                if s.dimension == dimension
                else s
                for s in scores
            ]
            trial_request = request.model_copy(update={"scores": trial, "objections": []}, deep=True)
            trial_verdict = evaluate_core(trial_request, cfg, compute_whatif=False)
            if trial_verdict.verdict == "GO" and trial_verdict.stability == "STABLE":
                suggestions.append(
                    (
                        delta,
                        dimension,
                        WhatIfChange(
                            change=f"Raise {dimension} from {current} to {round(current + delta, 2)}",
                            new_score=trial_verdict.score,
                            new_verdict="GO",
                            stable=True,
                        ),
                    )
                )
                break
    suggestions.sort(key=lambda item: item[0])
    return [item[2] for item in suggestions[:3]]


def evaluate_core(
    request: VerdictRequest,
    cfg: dict[str, Any],
    compute_whatif: bool = True,
) -> Verdict:
    scores = apply_challenges(request.scores, request.objections, cfg)
    gates, gate_reasons = evaluate_gates(scores, request.gates_input, request.profile, cfg)
    weights = weights_for(request.profile.goal, cfg)

    # A scorer that cannot cite evidence abstains. The engine, not the model,
    # turns that into INSUFFICIENT_EVIDENCE and never guesses.
    present = {s.dimension for s in scores}
    abstained = list(dict.fromkeys([*request.abstained, *[d for d in DIMENSIONS if d not in present]]))
    if abstained:
        return Verdict(
            idea_id=request.idea_id,
            version=request.version,
            run_id=request.run_id,
            verdict="INSUFFICIENT_EVIDENCE",
            stability="STABLE",
            score=0.0,
            confidence=0.0,
            gates=gates,
            weights={d: float(weights[d]) for d in DIMENSIONS},
            thresholds={k: float(v) for k, v in cfg["thresholds"].items()},
            scores=scores,
            weakest_dimension=None,
            what_would_make_go=[],
            sensitivity={"runs": 0, "flipped": 0},
            versions={
                "engine": cfg["engine_version"],
                "rubrics": cfg["rubrics_version"],
                "profile_weights": cfg["profile_weights_version"],
            },
            reasons=gate_reasons + [f"scorer abstained for: {', '.join(abstained)}"],
        )

    total = weighted_score(scores, weights)
    floors_ok = _floor_ok(scores, cfg)
    verdict = classify(total, floors_ok, cfg)

    confidence = overall_confidence(scores, request.gates_input.sources, cfg)
    reasons = list(gate_reasons)

    # Hard gates decide the verdict whatever the score (Project.md Section 5.2).
    if gates.evidence == "fail":
        verdict = "INSUFFICIENT_EVIDENCE"
    elif gates.feasibility == "fail" or gates.risk == "fail" or gates.duplicate == "fail":
        verdict = "NO-GO"
    elif confidence < cfg["confidence"]["abstain_below"]:
        verdict = "INSUFFICIENT_EVIDENCE"
        reasons.append(f"confidence {confidence} below abstain threshold")

    sensitivity = _sensitivity_runs(request, cfg, scores)
    stability: Stability = "BORDERLINE" if sensitivity["flipped"] else "STABLE"

    weakest = min(DIMENSIONS, key=lambda d: score_map(scores)[d].confidence)
    result = Verdict(
        idea_id=request.idea_id,
        version=request.version,
        run_id=request.run_id,
        verdict=verdict,
        stability=stability,
        score=total,
        confidence=confidence,
        gates=gates,
        weights={d: float(weights[d]) for d in DIMENSIONS},
        thresholds={k: float(v) for k, v in cfg["thresholds"].items()},
        scores=scores,
        weakest_dimension=weakest,
        what_would_make_go=[],
        sensitivity={k: v for k, v in sensitivity.items() if isinstance(v, int)},
        versions={
            "engine": cfg["engine_version"],
            "rubrics": cfg["rubrics_version"],
            "profile_weights": cfg["profile_weights_version"],
        },
        reasons=reasons,
    )
    if compute_whatif and verdict != "GO" and all(g == "pass" for g in gates.model_dump().values()):
        result.what_would_make_go = _what_would_make_go(request, cfg, scores)
    return result


def evaluate(request: VerdictRequest, config: dict[str, Any] | None = None) -> Verdict:
    """Pure entry point: same input (including config) always gives the same output."""
    return evaluate_core(request, _merge_config(config))
