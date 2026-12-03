"""M12 Critic and Guardrails — claim checks, injection defence, input rail, budget."""

from fastapi import FastAPI

from schemas.models import (
    BudgetDecision,
    BudgetRequest,
    ClaimCheckRequest,
    ClaimCheckResult,
    InputRailRequest,
    InputRailResult,
    SanitizeRequest,
    SanitizeResult,
)
from services.common.app import make_app
from services.critic.src.guardrails import (
    check_budget,
    check_claim,
    rail_input,
    sanitize_evidence,
)

app: FastAPI = make_app("M12 Critic", ready_note="guardrail rules m12@v1 loaded")


@app.post("/check", response_model=ClaimCheckResult)
def check(request: ClaimCheckRequest) -> ClaimCheckResult:
    return check_claim(request)


@app.post("/sanitize", response_model=SanitizeResult)
def sanitize(request: SanitizeRequest) -> SanitizeResult:
    return sanitize_evidence(request)


@app.post("/rail", response_model=InputRailResult)
def rail(request: InputRailRequest) -> InputRailResult:
    return rail_input(request)


@app.post("/approve", response_model=BudgetDecision)
def approve(request: BudgetRequest) -> BudgetDecision:
    return check_budget(request)
