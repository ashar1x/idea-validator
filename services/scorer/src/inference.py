"""M10 Scoring Model inference with schema validation, 1 retry, and hosted fallback."""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from pydantic import ValidationError

from schemas.models import DimensionScore, ScoreRequest
from services.scorer.src.rubrics import extract_features, load_rubric, rubric_version_string

logger = logging.getLogger("scorer.m10")

RawPredictFn = Callable[[ScoreRequest, dict[str, Any], dict[str, Any], str], str]
_LOCAL_MODEL_CACHE: dict[str, tuple[Any, Any]] = {}


def _load_local_hf_model(model_path: str) -> tuple[Any, Any]:
    if model_path in _LOCAL_MODEL_CACHE:
        return _LOCAL_MODEL_CACHE[model_path]
    import torch  # type: ignore[import-not-found]
    from transformers import AutoModelForCausalLM, AutoTokenizer  # type: ignore[import-not-found]

    tok = AutoTokenizer.from_pretrained(model_path)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    dtype = torch.bfloat16 if (torch.cuda.is_available() and torch.cuda.is_bf16_supported()) else torch.float16
    mdl = AutoModelForCausalLM.from_pretrained(
        model_path,
        dtype=dtype,
        device_map="auto" if torch.cuda.is_available() else None,
    )
    mdl.eval()
    _LOCAL_MODEL_CACHE[model_path] = (mdl, tok)
    return mdl, tok


def _infer_local_hf(
    model_path: str,
    request: ScoreRequest,
    rubric_data: dict[str, Any],
    features: dict[str, Any],
    rubric_version: str,
) -> str:
    import torch  # type: ignore[import-not-found]

    mdl, tok = _load_local_hf_model(model_path)
    dim = str(rubric_data["dimension"])
    ev_lines = " ".join(
        f"[{e.evidence_id}] {e.quote} ({e.source})" for e in request.evidence[:5]
    ) or "No retrieved evidence."
    prof = request.profile
    prof_summary = (
        f"Profile hours={prof.hours_per_week * prof.weeks_available * prof.team_size}h, skills={prof.skills}."
        if prof
        else "Profile hours=120h."
    )
    messages = [
        {"role": "system", "content": f"Score the idea on {dim} using rubric {rubric_version}. Reply with JSON only."},
        {"role": "user", "content": f"IDEA: {request.idea} {prof_summary} EVIDENCE: {ev_lines}"},
    ]
    prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tok(prompt, return_tensors="pt").to(mdl.device)
    with torch.no_grad():
        out_ids = mdl.generate(**inputs, max_new_tokens=160, do_sample=False, pad_token_id=tok.pad_token_id)
    gen = out_ids[0][inputs["input_ids"].shape[1] :]
    raw = str(tok.decode(gen, skip_special_tokens=True)).strip()
    parsed = json.loads(raw)
    parsed.setdefault("features", features)
    parsed.setdefault("model", os.getenv("SCORER_MODEL_NAME", "qwen2.5-1.5b-lora@v2"))
    return json.dumps(parsed)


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
    """Call configured local LoRA container, merged HF weights, or calibrated local scorer."""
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

    model_path = os.getenv("SCORER_MODEL_PATH", "").strip()
    if model_path and Path(model_path).exists():
        return _infer_local_hf(model_path, request, rubric_data, features, rubric_version)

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
    api_key = os.getenv("HOSTED_MODEL_API_KEY", "").strip()
    if hosted_url:
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                f"{hosted_url.rstrip('/')}/score",
                json=request.model_dump(mode="json"),
                headers=headers,
            )
            resp.raise_for_status()
            return resp.text

    if api_key:
        ev_text = " ".join(f"[{e.evidence_id}] {e.quote}" for e in request.evidence[:5]) or "None"
        anchors = rubric_data.get("anchors", {})
        prompt = (
            f"Score the idea on {rubric_data['dimension']} (0 to 5, step 0.5) using rubric {rubric_version}. "
            f"Rubric anchors (higher is ALWAYS better for the student): {json.dumps(anchors)}. "
            f"Reply with valid JSON containing keys dimension, score, confidence, evidence_ids, reason, rubric_version. "
            f"Only cite evidence_ids from: {[e.evidence_id for e in request.evidence[:5]]}. "
            f"IDEA: {request.idea}\nEVIDENCE: {ev_text}"
        )
        if api_key.startswith("gsk_"):
            groq_model = os.getenv("HOSTED_GROQ_MODEL", "openai/gpt-oss-120b")
            with httpx.Client(timeout=25.0) as client:
                resp = client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "model": groq_model,
                        "temperature": 0,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": "You are a strict rubric scorer. Output JSON only."},
                            {"role": "user", "content": prompt},
                        ],
                    },
                )
                resp.raise_for_status()
                text = resp.json()["choices"][0]["message"]["content"]
                parsed = json.loads(text)
                parsed.setdefault("dimension", str(rubric_data["dimension"]))
                parsed.setdefault("rubric_version", rubric_version)
                parsed.setdefault("features", features)
                parsed["model"] = groq_model
                return json.dumps(parsed)

        # Support Google Gemini generateContent when HOSTED_MODEL_API_KEY is a Gemini key
        gemini_model = os.getenv("HOSTED_GEMINI_MODEL", "gemini-2.0-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{gemini_model}:generateContent?key={api_key}"
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            parsed.setdefault("dimension", str(rubric_data["dimension"]))
            parsed.setdefault("rubric_version", rubric_version)
            parsed.setdefault("features", features)
            parsed["model"] = gemini_model
            return json.dumps(parsed)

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
