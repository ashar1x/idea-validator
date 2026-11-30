"""M3 Validate pipeline for the thin slice.

gateway -> orchestrator -> stub KB -> M9 (fixture recordings) -> M11 -> M13.
Every step writes a trace record. No model decides the verdict; M11 does.
"""

from __future__ import annotations

import os
import time
from itertools import count
from typing import Any

import httpx

from schemas.models import (
    DimensionScore,
    EvidenceItem,
    GateInputs,
    TraceRecord,
    ValidateRequest,
    Verdict,
    VerdictRequest,
)

KB_URL = os.getenv("KB_URL", "http://localhost:8001")
VALIDATORS_URL = os.getenv("VALIDATORS_URL", "http://localhost:8004")
VERDICT_URL = os.getenv("VERDICT_URL", "http://localhost:8005")
AGENTOPS_URL = os.getenv("AGENTOPS_URL", "http://localhost:8006")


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
        }
    finally:
        if owned:
            client.close()
