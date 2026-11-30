"""M1 Web UI and API Gateway — the only entrance to the system."""

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from services.common.app import make_app

app: FastAPI = make_app("M1 Gateway", ready_note="API address is set at runtime")


@app.post("/auth/register")
def register() -> dict:
    return {"status": "stub", "endpoint": "register"}


@app.post("/auth/login")
def login() -> dict:
    return {"status": "stub", "endpoint": "login"}


@app.get("/profile")
@app.put("/profile")
def profile() -> dict:
    return {"status": "stub", "endpoint": "profile"}


@app.post("/discover")
@app.post("/validate")
def start_run() -> dict:
    return {"run_id": "run_stub", "status": "stub"}


@app.get("/runs/{run_id}")
@app.get("/runs/{run_id}/events")
def run_status(run_id: str) -> dict:
    return {"run_id": run_id, "status": "stub", "events": []}


@app.post("/runs/{run_id}/answer")
@app.post("/runs/{run_id}/approve")
def run_action(run_id: str) -> dict:
    return {"run_id": run_id, "status": "stub"}


@app.post("/ideas/{idea_id}/challenge")
@app.post("/ideas/{idea_id}/whatif")
def idea_action(idea_id: str) -> dict:
    return {"idea_id": idea_id, "status": "stub"}


@app.get("/ideas")
@app.get("/compare")
def history() -> dict:
    return {"ideas": [], "status": "stub"}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """<!doctype html><html><head><title>Idea Validator</title></head>
<body><h1>Idea Generator with Go / No-Go</h1>
<p>Profile · Discover · Validate · Verdict card · Challenge · What-if · History</p>
<p><a href="/health">health</a> · <a href="/ready">ready</a> · <a href="/metrics">metrics</a></p>
</body></html>"""
