"""M9 Validation agents — four scorers in parallel (thin slice uses fixtures)."""

from fastapi import FastAPI

from schemas.models import ValidatorRequest, ValidatorResponse
from services.common.app import make_app
from services.validators.src.scorers import score_idea

app: FastAPI = make_app("M9 Validators", ready_note="scorer fixtures loaded")


@app.post("/score-all", response_model=ValidatorResponse)
def score_all(request: ValidatorRequest) -> ValidatorResponse:
    return score_idea(request.idea_id, request.idea, request.evidence)
