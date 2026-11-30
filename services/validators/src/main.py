"""M9 Validation agents — four scorers in parallel, each evidence-bound."""

from fastapi import FastAPI

from services.common.app import make_app, stub

app: FastAPI = make_app("M9 Validators", ready_note="scorer and KB reachable")


@app.post("/score-all")
def score_all() -> dict:
    return stub("validators.score_all")
