"""M1 Web UI and API Gateway — thin slice proxy + verdict-card UI."""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from services.common.app import make_app

ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://localhost:8002")
STATIC = Path(__file__).resolve().parents[1] / "static"

app: FastAPI = make_app("M1 Gateway", ready_note="API address is set at runtime")


def _proxy(path: str, payload: dict | None = None, method: str = "GET") -> dict:
    try:
        with httpx.Client(timeout=30.0) as client:
            if method == "POST":
                response = client.post(f"{ORCHESTRATOR_URL}{path}", json=payload)
            else:
                response = client.get(f"{ORCHESTRATOR_URL}{path}")
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"orchestrator unavailable: {exc}") from exc


@app.post("/validate")
async def validate(request: Request) -> dict:
    return _proxy("/validate", await request.json(), method="POST")


@app.get("/runs/{run_id}")
def run(run_id: str) -> dict:
    return _proxy(f"/runs/{run_id}")


@app.get("/runs/{run_id}/events")
def events(run_id: str) -> dict:
    return _proxy(f"/runs/{run_id}/events")


@app.post("/discover")
async def discover(request: Request) -> dict:
    return _proxy("/discover", await request.json(), method="POST")


@app.get("/", response_class=FileResponse)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}
