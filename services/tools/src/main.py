"""M5 Tool Layer — the single controlled exit to the internet."""

from fastapi import FastAPI

from services.common.app import make_app, stub

app: FastAPI = make_app("M5 Tool Layer", ready_note="allow-list and rate limiter loaded")


@app.post("/fetch")
def fetch() -> dict:
    return stub("tools.fetch")
