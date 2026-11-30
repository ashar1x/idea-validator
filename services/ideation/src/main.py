"""M8 Idea Generator — Ideator, Gap Analyst and Skeptic debate."""

from fastapi import FastAPI

from services.common.app import make_app, stub

app: FastAPI = make_app("M8 Ideation", ready_note="KB and M7 gaps reachable")


@app.post("/ideas")
def propose() -> dict:
    return stub("ideation.propose")


@app.post("/ideas/{idea_id}/debate")
def debate(idea_id: str) -> dict:
    return {"idea_id": idea_id, "round": 0, **stub("ideation.debate")}
