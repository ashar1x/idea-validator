"""M13 AgenticOps — tracing, budgets, registry, evaluation, drift and dashboard."""

from fastapi import FastAPI

from services.common.app import make_app, stub

app: FastAPI = make_app("M13 AgenticOps", ready_note="trace volume mounted")


@app.post("/trace")
def write_trace() -> dict:
    return stub("agentops.trace")


@app.get("/runs/{run_id}/trace")
def read_trace(run_id: str) -> dict:
    return {"run_id": run_id, "records": []}


@app.get("/drift")
def drift() -> dict:
    return stub("agentops.drift")
