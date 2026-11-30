"""M10 Scoring Model — rubric-scored DimensionScore JSON with fallback."""

from fastapi import FastAPI

from schemas.models import ScoreRequest
from services.common.app import make_app

app: FastAPI = make_app("M10 Scorer", ready_note="model loaded; hosted fallback configured")


@app.post("/score")
def score(request: ScoreRequest) -> dict:
    return {
        "dimension": request.rubric,
        "score": 0.0,
        "confidence": 0.0,
        "evidence_ids": [],
        "reason": "stub: replace with fine-tuned model output validated against DimensionScore",
        "rubric_version": request.rubric,
        "model": "stub@v0",
    }
