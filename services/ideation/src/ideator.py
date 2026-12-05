"""Ideator agent: proposes evidence-cited project ideas tailored to student profile."""

from __future__ import annotations

import hashlib

from schemas.models import EvidenceItem, NicheGap, Profile
from services.ideation.src.clients import ProposedIdea


def _student_capacity(profile: Profile) -> float:
    return max(10.0, profile.hours_per_week * profile.weeks_available * profile.team_size)


def propose_ideas(
    *,
    profile: Profile,
    niche_wish: str,
    gaps: list[NicheGap],
    evidence: list[EvidenceItem],
    max_ideas: int = 4,
) -> list[ProposedIdea]:
    """Generate candidate ideas grounded in M6 evidence and M7 gaps."""
    capacity = _student_capacity(profile)
    ev_by_card: dict[str, list[EvidenceItem]] = {}
    for item in evidence:
        ev_by_card.setdefault(item.card_id, []).append(item)

    candidates: list[ProposedIdea] = []
    # 1) Propose from M7 gaps first when matching evidence exists
    for idx, gap in enumerate(gaps):
        matched_ids: list[str] = []
        for cid in gap.evidence_ids:
            if cid in ev_by_card:
                matched_ids.extend(e.evidence_id for e in ev_by_card[cid])
            elif any(e.evidence_id == cid for e in evidence):
                matched_ids.append(cid)
        if not matched_ids and evidence:
            matched_ids = [evidence[idx % len(evidence)].evidence_id]
        if not matched_ids:
            continue

        est_hours = round(min(capacity * 0.75, 45.0 + idx * 15.0), 1)
        idea_hash = hashlib.sha256(f"{gap.gap_id}:{gap.statement}".encode("utf-8")).hexdigest()[:8]
        candidates.append(
            ProposedIdea(
                idea_id=f"idea_{idea_hash}",
                title=f"{gap.niche_id.replace('-', ' ').title()} Gap Solver #{idx + 1}",
                pitch=(
                    f"Build a {profile.goal} solution addressing: {gap.statement} "
                    f"(using {', '.join(profile.skills[:3]) or 'python'})."
                ),
                niche_id=gap.niche_id,
                target_customer="students and developers",
                estimated_hours=est_hours,
                skills_used=list(profile.skills[:4]),
                evidence_ids=list(dict.fromkeys(matched_ids)),
                complaints=[gap.statement],
            )
        )
        if len(candidates) >= max_ideas:
            return candidates

    # 2) Propose directly from top M6 evidence clusters if more ideas are needed
    for idx, item in enumerate(evidence):
        if len(candidates) >= max_ideas:
            break
        niche_label = (niche_wish.strip() or item.source).lower().replace(" ", "-")
        est_hours = round(min(capacity * 0.8, 35.0 + idx * 12.0), 1)
        idea_hash = hashlib.sha256(f"{item.evidence_id}:{niche_wish}".encode("utf-8")).hexdigest()[:8]
        candidates.append(
            ProposedIdea(
                idea_id=f"idea_{idea_hash}",
                title=f"Focused Tool for {item.source.title()} Pain ({item.card_id})",
                pitch=(
                    f"Address '{item.quote[:110]}' as a {profile.goal} project "
                    f"for {niche_wish or 'target users'}."
                ),
                niche_id=niche_label,
                target_customer="target niche practitioners",
                estimated_hours=est_hours,
                skills_used=list(profile.skills[:4]),
                evidence_ids=[item.evidence_id],
                complaints=[item.quote],
            )
        )
    return candidates
