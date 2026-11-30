"""M3 Orchestrator — Discover and Validate state machines (thin scaffold)."""

from fastapi import FastAPI

from services.common.app import make_app, stub

app: FastAPI = make_app("M3 Orchestrator", ready_note="state machines loaded")


@app.post("/discover")
def discover() -> dict:
    return stub("orchestrator.discover")


@app.post("/validate")
def validate() -> dict:
    return stub("orchestrator.validate")


@app.post("/runs/{run_id}/resume")
def resume(run_id: str) -> dict:
    return {"run_id": run_id, **stub("orchestrator.resume")}
