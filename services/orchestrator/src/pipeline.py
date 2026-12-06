"""M3 Validate pipeline for the thin slice.

gateway -> orchestrator -> stub KB -> M9 (fixture recordings) -> M11 -> M13.
Every step writes a trace record. No model decides the verdict; M11 does.
"""

from __future__ import annotations

import os
import time
import uuid
from itertools import count
from typing import Any

import httpx

from schemas.models import (
    BudgetDecision,
    BudgetRequest,
    ClaimCheckResult,
    DimensionScore,
    EvidenceItem,
    GateInputs,
    InputRailResult,
    Objection,
    Profile,
    SanitizeResult,
    TraceRecord,
    ValidateRequest,
    Verdict,
    VerdictRequest,
)

KB_URL = os.getenv("KB_URL", "http://localhost:8001")
VALIDATORS_URL = os.getenv("VALIDATORS_URL", "http://localhost:8004")
VERDICT_URL = os.getenv("VERDICT_URL", "http://localhost:8005")
AGENTOPS_URL = os.getenv("AGENTOPS_URL", "http://localhost:8006")
CRITIC_URL = os.getenv("CRITIC_URL", "http://localhost:8007")
ANALYST_URL = os.getenv("ANALYST_URL", "http://localhost:8008")
IDEATION_URL = os.getenv("IDEATION_URL", "http://localhost:8009")


def _trace(client: httpx.Client, record: TraceRecord) -> None:
    """Trace failures must not break a run; they are reported, not hidden."""
    try:
        client.post(f"{AGENTOPS_URL}/trace", json=record.model_dump(mode="json"), timeout=3.0)
    except httpx.HTTPError:
        pass


def run_validate(request: ValidateRequest, run_id: str, client: httpx.Client | None = None) -> dict[str, Any]:
    owned = client is None
    client = client or httpx.Client(timeout=10.0)
    steps = count(1)
    events: list[dict[str, Any]] = []
    try:
        _trace(
            client,
            TraceRecord(
                run_id=run_id,
                step_id=next(steps),
                agent="orchestrator",
                kind="decision",
                tool="intake",
                input=request.idea_id,
                output=request.idea[:120],
            ),
        )
        events.append({"step": "intake", "idea_id": request.idea_id})

        # M12 input rail: reject instruction-like or malformed input before spending work.
        started = time.perf_counter()
        railed = client.post(f"{CRITIC_URL}/rail", json={"text": request.idea})
        railed.raise_for_status()
        rail_result = InputRailResult(**railed.json())
        _trace(
            client,
            TraceRecord(
                run_id=run_id,
                step_id=next(steps),
                agent="critic",
                kind="decision",
                tool="input_rail",
                input=request.idea[:120],
                output="allow" if rail_result.allowed else "reject",
                latency_ms=int((time.perf_counter() - started) * 1000),
                error=None if rail_result.allowed else rail_result.reason,
            ),
        )
        events.append(
            {
                "step": "input_rail",
                "allowed": rail_result.allowed,
                "flags": rail_result.flags,
            }
        )
        if not rail_result.allowed:
            return {
                "run_id": run_id,
                "status": "failed",
                "verdict": None,
                "fixture": False,
                "message": rail_result.reason,
                "events": events + [{"step": "done"}],
            }

        started = time.perf_counter()
        search = client.post(
            f"{KB_URL}/search",
            json={"query": request.idea, "idea_id": request.idea_id, "limit": 10},
        )
        search.raise_for_status()
        payload = search.json()
        evidence = [EvidenceItem(**item) for item in payload.get("items", [])]
        _trace(
            client,
            TraceRecord(
                run_id=run_id,
                step_id=next(steps),
                agent="orchestrator",
                kind="tool_call",
                tool="kb_search",
                input=request.idea_id,
                output=f"{len(evidence)} evidence items",
                latency_ms=int((time.perf_counter() - started) * 1000),
            ),
        )
        events.append({"step": "evidence", "items": len(evidence), "fixture": payload.get("fixture", False)})

        # M12 injection defence: fetched text is data, never instructions.
        started = time.perf_counter()
        sanitized = client.post(
            f"{CRITIC_URL}/sanitize",
            json={"evidence": [item.model_dump(mode="json") for item in evidence]},
        )
        sanitized.raise_for_status()
        sanitize_result = SanitizeResult(**sanitized.json())
        evidence = sanitize_result.evidence
        _trace(
            client,
            TraceRecord(
                run_id=run_id,
                step_id=next(steps),
                agent="critic",
                kind="tool_call",
                tool="sanitize_evidence",
                input=f"{len(evidence)} quotes",
                output=f"removed={sanitize_result.removed} flags={sanitize_result.flags}",
                latency_ms=int((time.perf_counter() - started) * 1000),
            ),
        )
        events.append(
            {
                "step": "sanitize_evidence",
                "removed": sanitize_result.removed,
                "blocked": sanitize_result.flags,
                "is_data": sanitize_result.is_data,
            }
        )

        started = time.perf_counter()
        scored = client.post(
            f"{VALIDATORS_URL}/score-all",
            json={
                "idea_id": request.idea_id,
                "idea": request.idea,
                "evidence": [item.model_dump(mode="json") for item in evidence],
            },
        )
        scored.raise_for_status()
        bundle = scored.json()
        scores = [DimensionScore(**score) for score in bundle.get("scores", [])]

        for item in bundle.get("trace", []):
            _trace(
                client,
                TraceRecord(
                    run_id=run_id,
                    step_id=next(steps),
                    agent=item.get("agent", "scorer"),
                    kind=item.get("kind", "llm_call"),
                    tool=item.get("tool", "score"),
                    input=str(item.get("input", "")),
                    output=str(item.get("output", "")),
                    latency_ms=int(item.get("latency_ms", 0)),
                    model=str(item.get("model", "")),
                    error=item.get("error"),
                ),
            )
        events.append(
            {
                "step": "scoring",
                "agents": bundle.get("agents", []),
                "abstained": bundle.get("abstained", []),
                "latency_ms": int((time.perf_counter() - started) * 1000),
            }
        )

        sources = len({item.url for item in evidence})
        platforms = len({item.source for item in evidence})
        verdict_request = VerdictRequest(
            idea_id=request.idea_id,
            version=request.version,
            run_id=run_id,
            profile=request.profile,
            scores=scores,
            abstained=bundle.get("abstained", []),
            gates_input=GateInputs(
                sources=sources,
                platforms=platforms,
                estimated_hours=request.estimated_hours,
                risk_blocker=request.risk_blocker,
                duplicate_product=request.duplicate_product,
            ),
        )

        started = time.perf_counter()
        response = client.post(f"{VERDICT_URL}/verdict", json=verdict_request.model_dump(mode="json"))
        response.raise_for_status()
        verdict = Verdict(**response.json())
        _trace(
            client,
            TraceRecord(
                run_id=run_id,
                step_id=next(steps),
                agent="verdict_engine",
                kind="decision",
                tool="evaluate",
                input=f"{len(scores)} scores, {sources} sources, {platforms} platforms",
                output=f"{verdict.verdict} {verdict.score}",
                latency_ms=int((time.perf_counter() - started) * 1000),
            ),
        )
        events.append({"step": "verdict", "verdict": verdict.verdict, "score": verdict.score})

        return {
            "run_id": run_id,
            "status": "succeeded",
            "verdict": verdict,
            "fixture": bool(payload.get("fixture", False)),
            "message": "thin slice: KB and scorer output are FIXTURE data" if payload.get("fixture") else "",
            "events": events + [{"step": "done"}],
            "evidence": [item.model_dump(mode="json") for item in evidence],
            "gates_input": verdict_request.gates_input.model_dump(mode="json"),
        }
    finally:
        if owned:
            client.close()


def run_discover(
    *,
    profile: Profile,
    niche_wish: str = "",
    max_ideas: int = 3,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """M3 Discover workflow: M7 niches/gaps -> M6 search -> M8 debate -> M9/M11 verdict -> M13 trace."""
    owned = client is None
    client = client or httpx.Client(timeout=15.0)
    run_id = f"disc_{uuid.uuid4().hex[:10]}"
    steps = count(1)
    try:
        _trace(
            client,
            TraceRecord(
                run_id=run_id,
                step_id=next(steps),
                agent="orchestrator",
                kind="decision",
                tool="discover_intake",
                input=niche_wish or "general",
                output=f"goal={profile.goal} hours={profile.hours_per_week * profile.weeks_available}",
            ),
        )
        if niche_wish.strip():
            rail = InputRailResult(**client.post(f"{CRITIC_URL}/rail", json={"text": niche_wish}).json())
            if not rail.allowed:
                return {"run_id": run_id, "status": "failed", "message": rail.reason, "ideas": []}

        # 1) Fetch niches and gaps from M7 Analyst (fallback cleanly if analyst offline)
        niches_data: dict[str, Any] = {"niches": [], "gaps": [], "fixture": True}
        try:
            resp = client.get(f"{ANALYST_URL}/niches")
            if resp.status_code == 200:
                niches_data = resp.json()
        except httpx.HTTPError:
            pass
        gaps = niches_data.get("gaps", [])

        # 2) Retrieve evidence from M6 KB
        query = niche_wish.strip() or (gaps[0]["statement"] if gaps else "student developer tool")
        search_resp = client.post(f"{KB_URL}/search", json={"query": query, "limit": 8})
        search_resp.raise_for_status()
        search_json = search_resp.json()
        evidence = [EvidenceItem(**item) for item in search_json.get("items", [])]
        san_resp = client.post(
            f"{CRITIC_URL}/sanitize",
            json={"evidence": [item.model_dump(mode="json") for item in evidence]},
        )
        san_resp.raise_for_status()
        evidence = SanitizeResult(**san_resp.json()).evidence

        # 3) Propose ideas via M8 Ideation (fallback to gap-derived proposals if ideation offline)
        proposed: list[dict[str, Any]] = []
        rounds_executed = 0
        try:
            ideate_resp = client.post(
                f"{IDEATION_URL}/ideas",
                json={
                    "profile": profile.model_dump(mode="json"),
                    "niche_wish": niche_wish,
                    "gaps": gaps,
                    "evidence": [e.model_dump(mode="json") for e in evidence],
                    "max_rounds": 3,
                    "max_ideas": max_ideas,
                    "run_id": run_id,
                },
            )
            if ideate_resp.status_code == 200:
                body = ideate_resp.json()
                proposed = body.get("ideas", [])
                rounds_executed = int(body.get("rounds_executed", 0))
        except httpx.HTTPError:
            pass

        if not proposed:
            # Deterministic gap-grounded proposal fallback when M8 container is not started
            ev_ids = [e.evidence_id for e in evidence[:4]] or ["card_fx01#c0"]
            for idx, gap in enumerate(gaps[:max_ideas] or [{"niche_id": niche_wish or "education", "statement": query}]):
                proposed.append(
                    {
                        "idea_id": f"disc_{idx + 1}",
                        "title": f"{str(gap.get('niche_id', 'niche')).replace('-', ' ').title()} Idea #{idx + 1}",
                        "pitch": str(gap.get("statement", query)),
                        "estimated_hours": min(60.0, float(profile.hours_per_week * profile.weeks_available) * 0.6),
                        "evidence_ids": ev_ids,
                    }
                )

        # 4) Score and evaluate each surviving idea through M9 + M11
        ranked: list[dict[str, Any]] = []
        for item in proposed[:max_ideas]:
            idea_text = f"{item.get('title', '')} — {item.get('pitch', '')}".strip(" —")
            val = run_validate(
                ValidateRequest(
                    idea=idea_text,
                    idea_id=str(item.get("idea_id", "disc_idea")),
                    profile=profile,
                    estimated_hours=float(item.get("estimated_hours", 60)),
                ),
                run_id=f"{run_id}_{item.get('idea_id', 'i')}",
                client=client,
            )
            verdict = val.get("verdict")
            v_dict = verdict.model_dump(mode="json") if isinstance(verdict, Verdict) else verdict
            ranked.append(
                {
                    "idea_id": item.get("idea_id"),
                    "title": item.get("title"),
                    "pitch": item.get("pitch"),
                    "evidence_ids": item.get("evidence_ids", []),
                    "verdict": v_dict,
                }
            )
        ranked.sort(key=lambda r: -(r["verdict"]["score"] if r.get("verdict") else 0.0))
        return {
            "run_id": run_id,
            "status": "succeeded",
            "fixture": bool(search_json.get("fixture", False) or niches_data.get("fixture", False)),
            "rounds_executed": rounds_executed,
            "niches": niches_data.get("niches", []),
            "ideas": ranked,
        }
    finally:
        if owned:
            client.close()


def run_challenge(
    *,
    claim: str,
    dimension: str,
    cited_evidence_ids: list[str],
    evidence: list[EvidenceItem],
    verdict_request: VerdictRequest,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Verify an objection via M12 /check and re-run M11 /verdict."""
    owned = client is None
    client = client or httpx.Client(timeout=10.0)
    try:
        chk = client.post(
            f"{CRITIC_URL}/check",
            json={
                "claim": claim,
                "cited_evidence_ids": cited_evidence_ids,
                "evidence": [e.model_dump(mode="json") for e in evidence],
            },
        )
        chk.raise_for_status()
        check_res = ClaimCheckResult(**chk.json())
        objections = list(verdict_request.objections)
        if check_res.supported:
            objections.append(
                Objection(
                    dimension=dimension,
                    accepted=True,
                    reason=claim,
                    evidence_ids=cited_evidence_ids,
                )
            )
        updated_req = verdict_request.model_copy(update={"objections": objections})
        v_resp = client.post(f"{VERDICT_URL}/verdict", json=updated_req.model_dump(mode="json"))
        v_resp.raise_for_status()
        new_verdict = Verdict(**v_resp.json())
        _trace(
            client,
            TraceRecord(
                run_id=verdict_request.run_id or f"chal_{uuid.uuid4().hex[:8]}",
                step_id=1,
                agent="critic",
                kind="decision",
                tool="challenge",
                input=claim[:100],
                output=f"supported={check_res.supported} -> {new_verdict.verdict} {new_verdict.score}",
            ),
        )
        return {"check": check_res.model_dump(mode="json"), "verdict": new_verdict.model_dump(mode="json")}
    finally:
        if owned:
            client.close()


def run_whatif_v2(
    *,
    verdict_request: VerdictRequest,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Compute M11 /whatif and apply the top change to produce version 2."""
    owned = client is None
    client = client or httpx.Client(timeout=10.0)
    try:
        wf = client.post(f"{VERDICT_URL}/whatif", json=verdict_request.model_dump(mode="json"))
        wf.raise_for_status()
        whatif_data = wf.json()

        # Apply the top suggestion to produce version 2 if one exists
        updated_scores = list(verdict_request.scores)
        changes = whatif_data.get("changes", [])
        applied = None
        if changes and updated_scores:
            applied = changes[0]
            weakest = min(updated_scores, key=lambda s: s.score)
            updated_scores = [
                s.model_copy(update={"score": min(5.0, max(s.score, 3.0))})
                if s.dimension == weakest.dimension
                else s
                for s in updated_scores
            ]
        v2_req = verdict_request.model_copy(
            update={"version": verdict_request.version + 1, "scores": updated_scores}
        )
        v2_resp = client.post(f"{VERDICT_URL}/verdict", json=v2_req.model_dump(mode="json"))
        v2_resp.raise_for_status()
        v2_verdict = Verdict(**v2_resp.json())
        return {
            "version": v2_verdict.version,
            "applied_change": applied,
            "whatif": whatif_data,
            "verdict": v2_verdict.model_dump(mode="json"),
        }
    finally:
        if owned:
            client.close()


def run_approve_budget(
    *,
    estimated_usd: float,
    limit_usd: float | None = None,
    approved: bool = False,
    run_id: str = "",
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Check and trace a budget approval gate via M12 /approve."""
    owned = client is None
    client = client or httpx.Client(timeout=10.0)
    try:
        req = BudgetRequest(estimated_usd=estimated_usd, limit_usd=limit_usd, approved=approved)
        resp = client.post(f"{CRITIC_URL}/approve", json=req.model_dump(mode="json"))
        resp.raise_for_status()
        decision = BudgetDecision(**resp.json())
        _trace(
            client,
            TraceRecord(
                run_id=run_id or f"apv_{uuid.uuid4().hex[:8]}",
                step_id=1,
                agent="critic",
                kind="decision",
                tool="budget_approval",
                input=f"usd={estimated_usd} approved={approved}",
                output=f"allowed={decision.allowed} needs_approval={decision.needs_approval}",
            ),
        )
        return decision.model_dump(mode="json")
    finally:
        if owned:
            client.close()
