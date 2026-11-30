"""M7 Niche and Trend Analyst (Aun provides cards, Ashar clusters them)."""

from fastapi import FastAPI

from services.common.app import make_app, stub

app: FastAPI = make_app("M7 Niche Analyst", ready_note="KB reachable via /search")


@app.get("/niches")
def niches() -> dict:
    return stub("analyst.niches")


@app.get("/niches/{niche_id}/gaps")
def gaps(niche_id: str) -> dict:
    return {"niche_id": niche_id, **stub("analyst.gaps")}
