"""M3 Orchestrator — thin-slice Validate run (state machine lands next)."""

from __future__ import annotations

import threading
import uuid

import httpx
from fastapi import FastAPI, HTTPException

from schemas.models import RunResponse, ValidateRequest
from services.common.app import make_app
from services.orchestrator.src.pipeline import run_validate

app: FastAPI = make_app("M3 Orchestrator", ready_note="thin-slice Validate pipeline")

_RUNS: dict[str, dict] = {}
_LOCK = threading.Lock()


@app.post("/validate")
def validate(request: ValidateRequest) -> dict:
    run_id = f"run_{uuid.uuid4().hex[:10]}"
    try:
        result = run_validate(request, run_id)
    except httpx.HTTPError as exc:
        result = {
            "run_id": run_id,
            "status": "failed",
            "verdict": None,
            "fixture": True,
            "message": f"downstream call failed: {exc}",
            "events": [],
        }
    except ValueError as exc:
        result = {
            "run_id": run_id,
            "status": "failed",
            "verdict": None,
            "fixture": True,
            "message": f"contract violation: {exc}",
            "events": [],
        }
    payload = RunResponse(**result).model_dump(mode="json")
    with _LOCK:
        _RUNS[run_id] = payload
    return payload


@app.get("/runs/{run_id}")
def get_run(run_id: str) -> dict:
    with _LOCK:
        payload = _RUNS.get(run_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="run not found")
    return payload


@app.get("/runs/{run_id}/events")
def get_events(run_id: str) -> dict:
    with _LOCK:
        payload = _RUNS.get(run_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="run not found")
    return {"run_id": run_id, "events": payload.get("events", [])}


@app.post("/discover")
def discover() -> dict:
    return {"status": "STUB", "message": "Discover state machine lands in the M3 commit", "fixture": True}
