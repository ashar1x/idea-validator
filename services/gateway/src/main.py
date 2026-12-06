"""M1 Web UI and API Gateway — full Discover + Validate + Profile/Ops proxy."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response

from services.common.app import make_app

ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://localhost:8002")
PROFILE_URL = os.getenv("PROFILE_URL", "http://localhost:8012")
AGENTOPS_URL = os.getenv("AGENTOPS_URL", "http://localhost:8006")
STATIC = Path(__file__).resolve().parents[1] / "static"

app: FastAPI = make_app("M1 Gateway", ready_note="API address is set at runtime")

_LOCAL_PROFILES: dict[str, dict[str, Any]] = {}
_LOCAL_RUNS: list[dict[str, Any]] = []


def _proxy(base: str, path: str, payload: dict | None = None, method: str = "GET", label: str = "upstream") -> dict:
    try:
        with httpx.Client(timeout=30.0) as client:
            if method == "POST":
                response = client.post(f"{base}{path}", json=payload)
            elif method == "PUT":
                response = client.put(f"{base}{path}", json=payload)
            else:
                response = client.get(f"{base}{path}")
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"{label} unavailable: {exc}") from exc


@app.post("/validate")
async def validate(request: Request) -> dict:
    body = await request.json()
    res = _proxy(ORCHESTRATOR_URL, "/validate", body, method="POST", label="orchestrator")
    if res.get("verdict"):
        _LOCAL_RUNS.append({"idea": body.get("idea", ""), "idea_id": body.get("idea_id", ""), **res})
    return res


@app.get("/runs/{run_id}")
def run(run_id: str) -> dict:
    return _proxy(ORCHESTRATOR_URL, f"/runs/{run_id}", label="orchestrator")


@app.get("/runs/{run_id}/events")
def events(run_id: str) -> dict:
    return _proxy(ORCHESTRATOR_URL, f"/runs/{run_id}/events", label="orchestrator")


@app.post("/discover")
async def discover(request: Request) -> dict:
    return _proxy(ORCHESTRATOR_URL, "/discover", await request.json(), method="POST", label="orchestrator")


@app.post("/challenge")
async def challenge(request: Request) -> dict:
    return _proxy(ORCHESTRATOR_URL, "/challenge", await request.json(), method="POST", label="orchestrator")


@app.post("/whatif")
async def whatif(request: Request) -> dict:
    return _proxy(ORCHESTRATOR_URL, "/whatif", await request.json(), method="POST", label="orchestrator")


@app.post("/approve")
async def approve(request: Request) -> dict:
    return _proxy(ORCHESTRATOR_URL, "/approve", await request.json(), method="POST", label="orchestrator")


@app.post("/auth/register")
async def register(request: Request) -> dict:
    body = await request.json()
    try:
        return _proxy(PROFILE_URL, "/auth/register", body, method="POST", label="profile")
    except HTTPException:
        return {"user_id": f"u_{abs(hash(body.get('email', 'demo'))) % 10000}", "email": body.get("email", "")}


@app.post("/auth/login")
async def login(request: Request) -> dict:
    body = await request.json()
    try:
        return _proxy(PROFILE_URL, "/auth/login", body, method="POST", label="profile")
    except HTTPException:
        return {"user_id": "u_demo", "token": "local-session", "email": body.get("email", "")}


@app.get("/profile")
def get_profile(user_id: str = "u_demo") -> dict:
    try:
        return _proxy(PROFILE_URL, f"/profile?user_id={user_id}", label="profile")
    except HTTPException:
        return _LOCAL_PROFILES.get(
            user_id,
            {
                "user_id": user_id,
                "skills": ["python", "react"],
                "hours_per_week": 10,
                "weeks_available": 12,
                "team_size": 1,
                "compute": "laptop",
                "goal": "portfolio",
                "interests": ["education"],
            },
        )


@app.put("/profile")
async def put_profile(request: Request) -> dict:
    body = await request.json()
    _LOCAL_PROFILES[str(body.get("user_id", "u_demo"))] = body
    try:
        return _proxy(PROFILE_URL, "/profile", body, method="PUT", label="profile")
    except HTTPException:
        return {"status": "saved", "profile": body}


@app.get("/history")
def history() -> dict:
    return {"items": list(reversed(_LOCAL_RUNS[-20:]))}


@app.get("/drift")
def drift() -> dict:
    return _proxy(AGENTOPS_URL, "/drift", label="agentops")


@app.get("/ops-metrics")
def ops_metrics() -> dict:
    return _proxy(AGENTOPS_URL, "/metrics", label="agentops")


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard() -> HTMLResponse:
    try:
        with httpx.Client(timeout=10.0) as client:
            r = client.get(f"{AGENTOPS_URL}/dashboard")
            r.raise_for_status()
            return HTMLResponse(r.text)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"agentops unavailable: {exc}") from exc


@app.get("/dashboard.css")
def dashboard_css() -> Response:
    try:
        with httpx.Client(timeout=10.0) as client:
            r = client.get(f"{AGENTOPS_URL}/dashboard.css")
            r.raise_for_status()
            return Response(r.text, media_type="text/css")
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"agentops unavailable: {exc}") from exc


@app.get("/metrics")
def agentops_metrics_proxy() -> dict:
    return _proxy(AGENTOPS_URL, "/metrics", label="agentops")


@app.get("/", response_class=FileResponse)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}
