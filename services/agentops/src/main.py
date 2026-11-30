"""M13 AgenticOps — trace writing and reading (thin slice).

Traces are append-only JSONL under one run id, as required by Guide Section 2.3.
Replay, budgets, registry, eval and drift land in the next commits.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI

from schemas.models import TraceRecord
from services.common.app import make_app

TRACE_DIR = Path(os.getenv("TRACE_DIR", "traces"))
TRACE_DIR.mkdir(parents=True, exist_ok=True)
_LOCK = threading.Lock()

app: FastAPI = make_app("M13 AgenticOps", ready_note="trace volume mounted")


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
    return {"status": "STUB", "note": "drift report needs real cards; not measured yet"}


@app.get("/metrics")
def metrics() -> dict:
    files = list(TRACE_DIR.glob("*.jsonl"))
    records = 0
    cache_hits = 0
    for file in files:
        for line in file.read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            records += 1
            try:
                cache_hits += int(bool(json.loads(line).get("cache_hit")))
            except json.JSONDecodeError:
                continue
    return {"runs": len(files), "trace_records": records, "cache_hits": cache_hits}
