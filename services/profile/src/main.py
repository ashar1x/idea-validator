"""M2 Profile, Session and Cache — layered routes/services/repositories."""

from fastapi import FastAPI

from services.common.app import make_app, stub

app: FastAPI = make_app("M2 Profile", ready_note="Postgres and Redis reachable")


@app.get("/profile")
@app.put("/profile")
def profile() -> dict:
    return stub("profile")


@app.post("/cache/invalidate")
def invalidate() -> dict:
    return stub("profile.cache.invalidate")
