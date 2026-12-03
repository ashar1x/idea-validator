"""M7 Niche and Trend Analyst — clustering, monthly trends and gaps.

``GET /niches`` serves the labelled fixture cards so the module runs before M6i
lands. ``POST /analyze`` is the real entry point: it analyses whatever cards the
knowledge base supplies and reports ``fixture=False``. Gap ids are card ids, so
M8 and M9 can cite the exact cards that justify a gap.
"""

from fastapi import FastAPI, HTTPException

from schemas.models import (
    NicheAnalysisRequest,
    NicheAnalysisResponse,
    NicheGap,
)
from services.analyst.src.niches import analyze_cards, analyze_fixture
from services.common.app import make_app

app: FastAPI = make_app("M7 Niche Analyst", ready_note="analysis rules m7@v1 loaded")


@app.get("/niches", response_model=NicheAnalysisResponse)
def niches() -> NicheAnalysisResponse:
    """Demo output over FIXTURE cards; the response says so."""
    return analyze_fixture()


@app.post("/analyze", response_model=NicheAnalysisResponse)
def analyze(request: NicheAnalysisRequest) -> NicheAnalysisResponse:
    """Analyse caller-supplied cards (real path once M6i/Aun supplies them)."""
    if not request.cards:
        raise HTTPException(status_code=400, detail="at least one card is required")
    return analyze_cards(request.cards, fixture=False, note="caller-supplied cards")


@app.get("/niches/{niche_id}/gaps", response_model=list[NicheGap])
def gaps(niche_id: str) -> list[NicheGap]:
    """Gaps for one fixture niche. M8 consumes these evidence ids."""
    analysis = analyze_fixture()
    known = {niche.niche_id for niche in analysis.niches}
    if niche_id not in known:
        raise HTTPException(status_code=404, detail=f"unknown niche: {niche_id}")
    return [gap for gap in analysis.gaps if gap.niche_id == niche_id]
