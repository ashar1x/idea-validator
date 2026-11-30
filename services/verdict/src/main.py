"""M11 Verdict Engine HTTP interface."""

from __future__ import annotations

import os

import yaml
from fastapi import FastAPI

from schemas.models import VerdictRequest
from services.verdict.src.engine import evaluate

app = FastAPI(title="M11 Verdict Engine")

CONFIG_PATH = os.getenv("VERDICT_CONFIG", "config/verdict.yaml")


def load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict:
    return {"status": "ready", "config": CONFIG_PATH}


@app.post("/verdict")
def verdict(request: VerdictRequest) -> dict:
    return evaluate(request, load_config()).model_dump()


@app.post("/whatif")
def whatif(request: VerdictRequest) -> dict:
    result = evaluate(request, load_config())
    return {
        "idea_id": result.idea_id,
        "version": result.version + 1,
        "verdict": result.verdict,
        "score": result.score,
        "changes": [change.model_dump() for change in result.what_would_make_go],
    }
