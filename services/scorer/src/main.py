"""M10 Scoring Model — rubric-scored DimensionScore JSON with retry and fallback."""

from __future__ import annotations

import time
from typing import Any

from fastapi import FastAPI, HTTPException, Response

from schemas.models import DimensionScore, ScoreRequest
from services.scorer.src.inference import RawPredictFn, score_with_fallback


def create_app(
    *,
    primary_fn: RawPredictFn | None = None,
    hosted_fn: RawPredictFn | None = None,
) -> FastAPI:
    application = FastAPI(title="M10 Scorer")
    stats: dict[str, Any] = {
        "requests": 0,
        "retries": 0,
        "fallbacks": 0,
        "total_latency_ms": 0.0,
        "fallback_events": [],
    }

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "M10 Scorer"}

    @application.get("/ready")
    def ready() -> dict[str, str]:
        return {
            "status": "ready",
            "service": "M10 Scorer",
            "note": "rubrics loaded; 1-retry and hosted fallback active",
        }

    @application.get("/metrics")
    def metrics() -> dict[str, Any]:
        reqs = int(stats["requests"])
        return {
            "service": "M10 Scorer",
            "requests": reqs,
            "retries": stats["retries"],
            "fallbacks": stats["fallbacks"],
            "avg_latency_ms": round(stats["total_latency_ms"] / reqs, 2) if reqs else 0.0,
            "fallback_events": list(stats["fallback_events"][-10:]),
        }

    @application.post("/score", response_model=DimensionScore)
    def score(request: ScoreRequest, response: Response) -> DimensionScore:
        started = time.perf_counter()
        stats["requests"] += 1
        try:
            outcome = score_with_fallback(
                request, primary_fn=primary_fn, hosted_fn=hosted_fn
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"scorer and fallback failed: {exc}") from exc
        finally:
            stats["total_latency_ms"] += (time.perf_counter() - started) * 1000.0

        stats["retries"] += outcome.retries
        if outcome.fallback_used:
            stats["fallbacks"] += 1
            stats["fallback_events"].append(
                {
                    "rubric": request.rubric,
                    "reason": outcome.fallback_reason,
                    "model": outcome.score.model,
                }
            )
        response.headers["X-Scorer-Retries"] = str(outcome.retries)
        response.headers["X-Scorer-Fallback"] = "true" if outcome.fallback_used else "false"
        return outcome.score

    return application


app: FastAPI = create_app()
