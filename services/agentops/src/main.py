"""M13 AgenticOps — trace writing and reading (thin slice).

Traces are append-only JSONL under one run id, as required by Guide Section 2.3.
The dashboard reads the same records through ``/metrics``; it reports only what
was actually traced, and says so when a path was never exercised.
"""

from __future__ import annotations

import json
import os
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, Response

from schemas.models import TraceRecord
from services.common.app import make_app

TRACE_DIR = Path(os.getenv("TRACE_DIR", "traces"))
TRACE_DIR.mkdir(parents=True, exist_ok=True)
STATIC = Path(__file__).resolve().parents[1] / "static"
_LOCK = threading.Lock()

# AgentOps supplies its own trace-backed /metrics instead of the generic one.
app: FastAPI = make_app("M13 AgenticOps", ready_note="trace volume mounted", add_metrics=False)


def _path(run_id: str) -> Path:
    safe = "".join(ch for ch in run_id if ch.isalnum() or ch in "-_")
    return TRACE_DIR / f"{safe}.jsonl"


@app.post("/trace")
def write_trace(record: TraceRecord) -> dict:
    payload = record.model_dump()
    payload["ts"] = (record.ts or datetime.now(timezone.utc)).isoformat()
    with _LOCK:
        with open(_path(record.run_id), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, default=str) + "\n")
    return {"status": "recorded", "run_id": record.run_id, "step_id": record.step_id}


@app.get("/runs/{run_id}/trace")
def read_trace(run_id: str) -> dict:
    path = _path(run_id)
    if not path.exists():
        return {"run_id": run_id, "records": []}
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return {"run_id": run_id, "records": records}


@app.get("/drift")
def drift() -> dict:
    report_path = Path(os.getenv("FRESHNESS_REPORT", "data/freshness_report.json"))
    all_records = records()
    verdict_counts: dict[str, int] = {}
    for item in all_records:
        if item.get("tool") == "evaluate":
            label = str(item.get("output") or "").split()[0] or "UNKNOWN"
            verdict_counts[label] = verdict_counts.get(label, 0) + 1
    if not report_path.exists():
        kb_url = os.getenv("KB_URL", "").strip()
        kb_info: dict[str, Any] = {}
        if kb_url:
            try:
                import httpx

                resp = httpx.get(f"{kb_url.rstrip('/')}/metrics", timeout=3.0)
                if resp.status_code == 200:
                    kb_info = resp.json()
            except Exception:
                pass
        return {
            "status": "ok" if kb_info else "partial",
            "note": "live KB metrics + traced verdicts" if kb_info else "freshness_report.json not found; showing traced verdict distribution only",
            "total_cards": kb_info.get("cards", 0),
            "total_chunks": kb_info.get("chunks", 0),
            "verdict_distribution": verdict_counts,
            "traced_verdicts": sum(verdict_counts.values()),
        }
    freshness = json.loads(report_path.read_text(encoding="utf-8"))
    return {
        "status": "ok",
        "total_cards": freshness.get("total_cards", 0),
        "total_chunks": freshness.get("total_chunks", 0),
        "sources_count": freshness.get("sources_count", 0),
        "by_source": freshness.get("by_source", {}),
        "niches_count": freshness.get("niches_count", 0),
        "oldest_date": freshness.get("oldest_date"),
        "newest_date": freshness.get("newest_date"),
        "verdict_distribution": verdict_counts,
        "traced_verdicts": sum(verdict_counts.values()),
    }


def records() -> list[dict[str, Any]]:
    """Every trace record on disk, newest file last."""
    result: list[dict[str, Any]] = []
    for file in sorted(TRACE_DIR.glob("*.jsonl")):
        for line in file.read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            try:
                result.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return result


def aggregate(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Derive dashboard numbers from trace records only.

    A count of zero means the path was not exercised, not that it is free.
    The dashboard labels fixture and no-model runs so nobody reads a zero cost
    as a real price.
    """
    verdicts = [item for item in items if item.get("tool") == "evaluate"]
    cost = sum(float(item.get("cost_usd") or 0) for item in items)
    cache_hits = sum(int(bool(item.get("cache_hit"))) for item in items)

    latencies: dict[str, list[float]] = {}
    fallbacks = 0
    approvals = 0
    blocked = 0
    for item in items:
        agent = str(item.get("agent") or "unknown")
        latencies.setdefault(agent, []).append(float(item.get("latency_ms") or 0))
        text = " ".join(
            (str(item.get("tool") or ""), str(item.get("output") or ""), str(item.get("error") or ""))
        ).lower()
        if "fallback" in text:
            fallbacks += 1
        if "approval" in text:
            approvals += 1
        output = str(item.get("output") or "").lower()
        removed = re.search(r"removed=(\d+)", output)
        if removed:
            blocked += int(removed.group(1))
        if item.get("tool") == "input_rail" and output == "reject":
            blocked += 1

    return {
        "runs": len(list(TRACE_DIR.glob("*.jsonl"))),
        "trace_records": len(items),
        "cache_hits": cache_hits,
        "cache_hit_rate": round(cache_hits / len(items), 4) if items else 0.0,
        "verdicts": len(verdicts),
        "cost_usd_total": round(cost, 6),
        "cost_per_verdict": round(cost / len(verdicts), 6) if verdicts else 0.0,
        "latency_ms_by_agent": {
            agent: round(sum(values) / len(values), 1) for agent, values in sorted(latencies.items())
        },
        "fallbacks": fallbacks,
        "approvals": approvals,
        "blocked_injections": blocked,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "append-only trace JSONL under TRACE_DIR",
    }


@app.get("/metrics")
def metrics() -> dict:
    return aggregate(records())


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard() -> HTMLResponse:
    return HTMLResponse((STATIC / "dashboard.html").read_text(encoding="utf-8"))


@app.get("/dashboard.css")
def dashboard_css() -> Response:
    return Response((STATIC / "dashboard.css").read_text(encoding="utf-8"), media_type="text/css")
