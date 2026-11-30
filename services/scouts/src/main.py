"""M4 Scout agents — HN, GitHub, Reddit; internet only through M5."""

from fastapi import FastAPI

from services.common.app import make_app, stub

app: FastAPI = make_app("M4 Scouts", ready_note="M5 /fetch reachable")


@app.post("/scout")
def scout() -> dict:
    return stub("scouts.run")


@app.post("/scout/{source}")
def scout_source(source: str) -> dict:
    return {"source": source, **stub("scouts.source")}
