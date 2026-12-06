"""Skeptic agent: raises evidence-backed objections against candidate ideas."""

from __future__ import annotations

from dataclasses import dataclass

from schemas.models import EvidenceItem, Profile
from services.ideation.src.clients import ProposedIdea


@dataclass
class SkepticObjection:
    idea_id: str
    claim: str
    cited_evidence_ids: list[str]
    fatal: bool


def challenge_idea(
    idea: ProposedIdea,
    *,
    profile: Profile,
    evidence: list[EvidenceItem],
    round_num: int,
) -> list[SkepticObjection]:
    """Generate targeted objections citing retrieved evidence where available."""
    objections: list[SkepticObjection] = []
    capacity = profile.hours_per_week * profile.weeks_available * profile.team_size

    # 1) Scope / capacity challenge
    if capacity > 0 and idea.estimated_hours > capacity:
        cited = idea.evidence_ids[:1]
        objections.append(
            SkepticObjection(
                idea_id=idea.idea_id,
                claim=(
                    f"Estimated effort {idea.estimated_hours:g}h exceeds student capacity "
                    f"{capacity:g}h for this project."
                ),
                cited_evidence_ids=cited,
                fatal=True,
            )
        )

    # 2) Crowded / duplicate challenge grounded in retrieved quotes
    ev_map = {e.evidence_id: e for e in evidence}
    for eid in idea.evidence_ids:
        item = ev_map.get(eid)
        if item is None:
            continue
        lower = item.quote.lower()
        if round_num >= 1 and ("already solved" in lower or "saturated" in lower or "clone" in lower):
            objections.append(
                SkepticObjection(
                    idea_id=idea.idea_id,
                    claim=f"Market saturated or already solved: {item.quote}",
                    cited_evidence_ids=[eid],
                    fatal=True,
                )
            )
        elif round_num >= 2 and "slow" in lower and not idea.missing_features:
            objections.append(
                SkepticObjection(
                    idea_id=idea.idea_id,
                    claim=f"Existing tools already cover core workflow: {item.quote}",
                    cited_evidence_ids=[eid],
                    fatal=False,
                )
            )

    # 3) Missing evidence citation challenge
    if not idea.evidence_ids:
        objections.append(
            SkepticObjection(
                idea_id=idea.idea_id,
                claim="Idea has zero retrieved evidence citations.",
                cited_evidence_ids=[],
                fatal=True,
            )
        )

    return objections
