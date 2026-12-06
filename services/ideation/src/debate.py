"""Bounded 3-round Ideator + Gap Analyst + Skeptic + Critic debate orchestrator."""

from __future__ import annotations

import re
import uuid
from itertools import count
from typing import Any

from schemas.models import EvidenceItem, NicheGap, TraceRecord
from services.ideation.src.clients import (
    DebateRoundSummary,
    IdeationRequest,
    IdeationResponse,
    ProposedIdea,
    ServiceClients,
)
from services.ideation.src.gap_analyst import enrich_with_gaps
from services.ideation.src.ideator import propose_ideas
from services.ideation.src.skeptic import challenge_idea

HARD_MAX_ROUNDS = 3
_WORD = re.compile(r"[a-z0-9]+")


def _local_claim_check(
    claim: str, cited_ids: list[str], evidence: list[EvidenceItem]
) -> tuple[bool, str]:
    """Local fallback matching M12's lexical rule when Critic HTTP is offline."""
    if not cited_ids:
        return False, "no evidence ids cited"
    by_id = {e.evidence_id: e for e in evidence}
    missing = [eid for eid in cited_ids if eid not in by_id]
    if missing:
        return False, f"evidence ids not retrieved: {', '.join(missing)}"
    claim_terms = {w for w in _WORD.findall(claim.lower()) if len(w) >= 3}
    quote_terms = {
        w
        for eid in cited_ids
        for w in _WORD.findall(by_id[eid].quote.lower())
        if len(w) >= 3
    }
    if not claim_terms:
        return False, "empty claim"
    overlap = len(claim_terms & quote_terms) / len(claim_terms)
    if overlap < 0.2:
        return False, f"term overlap {overlap:.2f} below 0.20"
    return True, f"supported (overlap {overlap:.2f})"


def _verify_objection(
    clients: ServiceClients | None,
    claim: str,
    cited_ids: list[str],
    evidence: list[EvidenceItem],
) -> tuple[bool, str]:
    """Use M12 /check when reachable; fall back to local lexical check."""
    if clients is not None and clients._critic_client is not None:
        result = clients.check_claim(claim, cited_ids, evidence)
        return result.supported, result.reason
    if clients is not None:
        try:
            result = clients.check_claim(claim, cited_ids, evidence)
            return result.supported, result.reason
        except Exception:
            pass
    return _local_claim_check(claim, cited_ids, evidence)


def run_ideation_debate(
    request: IdeationRequest,
    *,
    clients: ServiceClients | None = None,
) -> IdeationResponse:
    run_id = request.run_id or f"ideate_{uuid.uuid4().hex[:10]}"
    rounds_limit = min(max(1, request.max_rounds), HARD_MAX_ROUNDS)
    steps = count(1)
    trace_records: list[dict[str, Any]] = []

    def emit(agent: str, kind: str, tool: str, inp: str, out: str) -> None:
        rec = TraceRecord(
            run_id=run_id,
            step_id=next(steps),
            agent=agent,
            kind=kind,  # type: ignore[arg-type]
            tool=tool,
            input=inp,
            output=out,
        )
        trace_records.append(rec.model_dump(mode="json"))
        if clients is not None:
            clients.write_trace(rec)

    # Gather gaps from M7 if not supplied
    gaps: list[NicheGap] = list(request.gaps)
    if not gaps and clients is not None:
        try:
            gaps = clients.fetch_gaps()
            emit("ideator", "tool_call", "analyst_niches", "GET /niches", f"{len(gaps)} gaps")
        except Exception as exc:
            emit("ideator", "tool_call", "analyst_niches", "GET /niches", f"fallback: {exc}")

    # Gather evidence from M6 if not supplied
    evidence: list[EvidenceItem] = list(request.evidence)
    if not evidence and clients is not None:
        try:
            query = request.niche_wish or " ".join(request.profile.interests) or "student project"
            evidence = clients.search_kb(query, limit=10)
            emit("ideator", "tool_call", "kb_search", query, f"{len(evidence)} evidence items")
        except Exception as exc:
            emit("ideator", "tool_call", "kb_search", request.niche_wish, f"fallback: {exc}")

    active = propose_ideas(
        profile=request.profile,
        niche_wish=request.niche_wish,
        gaps=gaps,
        evidence=evidence,
        max_ideas=request.max_ideas,
    )
    emit("ideator", "llm_call", "propose_ideas", request.niche_wish or "general", f"{len(active)} proposed")

    active = enrich_with_gaps(active, evidence)
    emit("gap_analyst", "llm_call", "enrich_with_gaps", f"{len(active)} ideas", "complaints attached")

    dropped: list[ProposedIdea] = []
    debate_log: list[DebateRoundSummary] = []

    for round_num in range(1, rounds_limit + 1):
        if not active:
            break
        raised = 0
        accepted_count = 0
        discarded_count = 0
        dropped_this_round: list[str] = []
        next_active: list[ProposedIdea] = []

        for idea in active:
            objections = challenge_idea(
                idea, profile=request.profile, evidence=evidence, round_num=round_num
            )
            raised += len(objections)
            defeated = False
            acc_list = list(idea.objections_accepted)
            disc_list = list(idea.objections_discarded)

            for obj in objections:
                supported, reason = _verify_objection(
                    clients, obj.claim, obj.cited_evidence_ids, evidence
                )
                entry = {
                    "round": round_num,
                    "claim": obj.claim,
                    "evidence_ids": obj.cited_evidence_ids,
                    "reason": reason,
                }
                if supported:
                    accepted_count += 1
                    acc_list.append(entry)
                    if obj.fatal:
                        defeated = True
                else:
                    discarded_count += 1
                    disc_list.append(entry)

            if defeated:
                dropped_this_round.append(idea.idea_id)
                dropped.append(
                    idea.model_copy(
                        update={
                            "surviving": False,
                            "drop_reason": acc_list[-1]["claim"],
                            "objections_accepted": acc_list,
                            "objections_discarded": disc_list,
                        }
                    )
                )
            else:
                next_active.append(
                    idea.model_copy(
                        update={
                            "objections_accepted": acc_list,
                            "objections_discarded": disc_list,
                        }
                    )
                )

        emit(
            "skeptic",
            "decision",
            f"debate_round_{round_num}",
            f"{len(active)} candidates",
            f"raised={raised} accepted={accepted_count} dropped={len(dropped_this_round)}",
        )
        debate_log.append(
            DebateRoundSummary(
                round=round_num,
                proposed=len(active),
                objections_raised=raised,
                objections_accepted=accepted_count,
                objections_discarded=discarded_count,
                dropped_ids=dropped_this_round,
            )
        )
        active = next_active

    return IdeationResponse(
        run_id=run_id,
        rounds_executed=len(debate_log),
        ideas=active,
        dropped=dropped,
        debate_log=debate_log,
        trace=trace_records,
    )
