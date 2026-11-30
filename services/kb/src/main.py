"""M6 Knowledge Base — hybrid search with evidence ids."""

from fastapi import FastAPI

from services.common.app import make_app, stub

app: FastAPI = make_app("M6 Knowledge Base", ready_note="vector store reachable")


@app.post("/search")
def search() -> dict:
    return stub("kb.search")


@app.get("/cards/{card_id}")
def card(card_id: str) -> dict:
    return {"card_id": card_id, **stub("kb.card")}


@app.get("/freshness")
def freshness() -> dict:
    return stub("kb.freshness")
