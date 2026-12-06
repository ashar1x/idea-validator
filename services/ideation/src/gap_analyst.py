"""Gap Analyst agent: enriches candidate ideas with complaints and missing features."""

from __future__ import annotations

import re

from schemas.models import EvidenceItem
from services.ideation.src.clients import ProposedIdea

_WORD = re.compile(r"[a-z0-9]+")


def _terms(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if len(w) >= 4}


def enrich_with_gaps(
    ideas: list[ProposedIdea],
    evidence: list[EvidenceItem],
) -> list[ProposedIdea]:
    """Attach matching user complaints and missing features backed by M6 evidence ids."""
    enriched: list[ProposedIdea] = []
    for idea in ideas:
        idea_terms = _terms(f"{idea.title} {idea.pitch} {idea.niche_id}")
        extra_complaints = list(idea.complaints)
        missing_features = list(idea.missing_features)
        cited = list(idea.evidence_ids)

        for item in evidence:
            quote_terms = _terms(item.quote)
            if idea_terms & quote_terms or item.evidence_id in cited:
                if item.quote not in extra_complaints:
                    extra_complaints.append(item.quote)
                if item.evidence_id not in cited:
                    cited.append(item.evidence_id)
                lower = item.quote.lower()
                if "offline" in lower and "Offline-first local sync" not in missing_features:
                    missing_features.append("Offline-first local sync")
                if "export" in lower and "Fast streaming CSV/JSON export" not in missing_features:
                    missing_features.append("Fast streaming CSV/JSON export")
                if "search" in lower and "Topic-indexed full-text search" not in missing_features:
                    missing_features.append("Topic-indexed full-text search")
                if "privacy" in lower and "Local-only processing without cloud upload" not in missing_features:
                    missing_features.append("Local-only processing without cloud upload")

        if not missing_features and extra_complaints:
            missing_features.append("Automated workflow addressing the cited complaint")

        enriched.append(
            idea.model_copy(
                update={
                    "complaints": extra_complaints[:4],
                    "missing_features": missing_features[:4],
                    "evidence_ids": cited[:6],
                }
            )
        )
    return enriched
