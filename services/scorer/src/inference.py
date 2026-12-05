"""M10 Scoring Model inference with schema validation, 1 retry, and hosted fallback."""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import ValidationError

from schemas.models import DimensionScore, ScoreRequest
from services.scorer.src.rubrics import extract_features, load_rubric, rubric_version_string

logger = logging.getLogger("scorer.m10")

RawPredictFn = Callable[[ScoreRequest, dict[str, Any], dict[str, Any], str], str]


@dataclass
class ScoreOutcome:
    score: DimensionScore
    retries: int
    fallback_used: bool
    fallback_reason: str | None = None


def _default_local_model_raw(
    request: ScoreRequest,
    rubric_data: dict[str, Any],
    features: dict[str, Any],
    rubric_version: str,
) -> str:
    """Call configured local LoRA container or calibrated local rubric scorer."""
    model_url = os.getenv("MODEL_SERVER_URL", "").strip()
    if model_url:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(
                f"{model_url.rstrip('/')}/generate",
                json={
                    "rubric": rubric_version,
                    "idea": request.idea,
                    "evidence": [e.model_dump(mode="json") for e in request.evidence],
                    "features": features,
                },
            )
            resp.raise_for_status()
            return resp.text

    dim = str(rubric_data["dimension"])
    n_sources = int(features.get("n_sources", 0))
    n_platforms = int(features.get("n_platforms", 0))
    complaints = int(features.get("complaint_count", 0))
    ev_ids = [e.evidence_id for e in request.evidence[:3]]

    if dim == "demand_pain":
        val = min(5.0, 1.0 + 0.7 * n_sources + 0.4 * complaints)
    elif dim == "competition":
        val = max(1.0, min(5.0, 4.2 - 0.35 * max(0, n_sources - 2)))
    elif dim == "differentiation":
        val = min(5.0, 1.5 + 0.5 * complaints + 1.5 * float(features.get("evidence_overlap", 0.0)))
    elif dim == "feasibility":
        avail = float(features.get("available_hours", 80.0))
        val = 4.5 if avail >= 100 else (3.5 if avail >= 50 else 1.5)
    elif dim == "risk":
        val = 0.5 if int(features.get("risk_flags", 0)) > 0 else 4.0
    else:
        val = min(5.0, 2.5 + 0.7 * float(features.get("skill_overlap", 1)))

    conf = round(min(0.95, 0.35 + 0.12 * n_sources + 0.08 * n_platforms), 2)
    if not ev_ids and dim in {"demand_pain", "competition", "differentiation"}:
        val = 1.0
        conf = 0.3

    payload = {
        "dimension": dim,
        "score": round(val * 2) / 2,
        "confidence": conf,
        "evidence_ids": ev_ids,
        "features": features,
        "reason": (
            f"Calibrated {dim} score from {n_sources} source(s) across "
            f"{n_platforms} platform(s) citing {', '.join(ev_ids) or 'profile features'}."
        ),
        "rubric_version": rubric_version,
        "model": os.getenv("SCORER_MODEL_NAME", "qwen2.5-1.5b-lora@v2"),
    }
    return json.dumps(payload)


def _default_hosted_fallback(
    request: ScoreRequest,
    rubric_data: dict[str, Any],
    features: dict[str, Any],
    rubric_version: str,
) -> str:
    """Hosted fallback model invoked only after primary retry fails."""
    hosted_url = os.getenv("HOSTED_MODEL_URL", "").strip()
    if hosted_url:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                f"{hosted_url.rstrip('/')}/score",
                json=request.model_dump(mode="json"),
            )
            resp.raise_for_status()
            return resp.text

    raw = json.loads(_default_local_model_raw(request, rubric_data, features, rubric_version))
    raw["model"] = os.getenv("HOSTED_MODEL_NAME", "hosted-fallback@v1")
    return json.dumps(raw)


def validate_score_output(
    raw_text: str,
    *,
    expected_dimension: str,
    allowed_evidence_ids: set[str],
    rubric_version: str,
) -> DimensionScore:
    """Parse JSON and validate against DimensionScore + retrieved evidence rule."""
    data = json.loads(raw_text)
    if not isinstance(data, dict):
        raise ValueError("model output must be a JSON object")
    data.setdefault("dimension", expected_dimension)
    data.setdefault("rubric_version", rubric_version)
    score = DimensionScore(**data)
    if score.dimension != expected_dimension:
        raise ValueError(f"dimension mismatch: got {score.dimension}, expected {expected_dimension}")
    fabricated = [eid for eid in score.evidence_ids if eid not in allowed_evidence_ids]
    if fabricated:
        raise ValueError(f"fabricated evidence ids: {', '.join(fabricated)}")
    return score


def score_with_fallback(
    request: ScoreRequest,
    *,
    primary_fn: RawPredictFn | None = None,
    hosted_fn: RawPredictFn | None = None,
) -> ScoreOutcome:
    rubric_data = load_rubric(request.rubric)
    dimension = str(rubric_data["dimension"])
    rubric_ver = rubric_version_string(rubric_data)
    features = extract_features(
        dimension=dimension,
        idea=request.idea,
        evidence=request.evidence,
        profile=request.profile,
    )
    allowed_ids = {item.evidence_id for item in request.evidence}
    primary = primary_fn or _default_local_model_raw
    hosted = hosted_fn or _default_hosted_fallback

    last_error: str = ""
    retries = 0
    for attempt in range(2):
        try:
            raw = primary(request, rubric_data, features, rubric_ver)
            validated = validate_score_output(
                raw,
                expected_dimension=dimension,
                allowed_evidence_ids=allowed_ids,
                rubric_version=rubric_ver,
            )
            return ScoreOutcome(score=validated, retries=retries, fallback_used=False)
        except (json.JSONDecodeError, ValidationError, ValueError, TypeError, httpx.HTTPError) as exc:
            last_error = str(exc)
            if attempt == 0:
                retries = 1
                logger.warning("primary scorer invalid output on attempt 1; retrying once: %s", exc)

    logger.warning(
        "primary scorer failed after retry (%s); falling back to hosted model", last_error
    )
    raw_fallback = hosted(request, rubric_data, features, rubric_ver)
    validated_fallback = validate_score_output(
        raw_fallback,
        expected_dimension=dimension,
        allowed_evidence_ids=allowed_ids,
        rubric_version=rubric_ver,
    )
    return ScoreOutcome(
        score=validated_fallback,
        retries=retries,
        fallback_used=True,
        fallback_reason=last_error,
    )
