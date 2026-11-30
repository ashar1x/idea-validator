"""M12 Critic and Guardrails — claim checks and injection defence."""

from fastapi import FastAPI

from services.common.app import make_app, stub

app: FastAPI = make_app("M12 Critic", ready_note="rubric registry loaded")


@app.post("/check")
def check() -> dict:
    return stub("critic.check")


@app.post("/approve")
def approve() -> dict:
    return stub("critic.approve")
