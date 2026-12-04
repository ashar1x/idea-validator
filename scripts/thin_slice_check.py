"""End-to-end check of the thin vertical slice, without Docker.

Starts seven real uvicorn servers on free localhost ports:

    gateway -> orchestrator -> kb (fixture) -> critic -> validators (fixture)
            -> verdict -> agentops

Then posts one Validate request per demo idea and checks the verdict.

Run:
    python scripts/thin_slice_check.py

Exit code 0 = slice works. Non-zero = it does not. Every response is fixture data
and the script prints that out loud so nobody mistakes it for real retrieval.
"""

from __future__ import annotations

import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_started(server, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if server.started:
            return
        time.sleep(0.02)
    raise RuntimeError("uvicorn server did not start in time")


def demo_payload(idea_id: str, idea: str) -> dict:
    return {
        "idea": idea,
        "idea_id": idea_id,
        "estimated_hours": 60,
        "risk_blocker": None,
        "duplicate_product": None,
        "profile": {
            "user_id": "u_demo",
            "skills": ["python", "react"],
            "hours_per_week": 10,
            "weeks_available": 12,
            "team_size": 1,
            "compute": "laptop",
            "goal": "portfolio",
            "interests": ["education"],
        },
    }


def main() -> int:
    ports = {
        "kb": free_port(),
        "critic": free_port(),
        "validators": free_port(),
        "verdict": free_port(),
        "agentops": free_port(),
        "orchestrator": free_port(),
        "gateway": free_port(),
    }
    # A caller can keep the traces for the dashboard demo; otherwise use a fresh
    # temporary directory so a check never reads another run's data.
    trace_dir = Path(os.getenv("TRACE_DIR") or tempfile.mkdtemp(prefix="idea-validator-traces-"))
    trace_dir.mkdir(parents=True, exist_ok=True)

    # Environment must be set before the service modules are imported: the
    # orchestrator reads these URLs at import time.
    os.environ["KB_URL"] = f"http://127.0.0.1:{ports['kb']}"
    os.environ["CRITIC_URL"] = f"http://127.0.0.1:{ports['critic']}"
    os.environ["VALIDATORS_URL"] = f"http://127.0.0.1:{ports['validators']}"
    os.environ["VERDICT_URL"] = f"http://127.0.0.1:{ports['verdict']}"
    os.environ["AGENTOPS_URL"] = f"http://127.0.0.1:{ports['agentops']}"
    os.environ["ORCHESTRATOR_URL"] = f"http://127.0.0.1:{ports['orchestrator']}"
    os.environ["TRACE_DIR"] = str(trace_dir)

    import uvicorn

    from services.agentops.src.main import app as agentops_app
    from services.critic.src.main import app as critic_app
    from services.kb.src.main import app as kb_app
    from services.orchestrator.src.main import app as orchestrator_app
    from services.validators.src.main import app as validators_app
    from services.verdict.src.main import app as verdict_app

    # Gateway is imported last so it sees ORCHESTRATOR_URL.
    from services.gateway.src.main import app as gateway_app

    apps = {
        "kb": kb_app,
        "critic": critic_app,
        "validators": validators_app,
        "verdict": verdict_app,
        "agentops": agentops_app,
        "orchestrator": orchestrator_app,
        "gateway": gateway_app,
    }

    servers: dict[str, tuple] = {}
    for name, app in apps.items():
        config = uvicorn.Config(app, host="127.0.0.1", port=ports[name], log_level="warning")
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, name=f"uvicorn-{name}", daemon=True)
        thread.start()
        servers[name] = (server, thread)

    failures: list[str] = []
    try:
        for name, (server, _thread) in servers.items():
            wait_started(server)

        client = httpx.Client(timeout=30.0)
        try:
            for name, port in ports.items():
                ready = client.get(f"http://127.0.0.1:{port}/ready")
                ready.raise_for_status()
                print(f"  ready  {name:13s} :{port}  {ready.json().get('note', 'ok')}")

            gateway = f"http://127.0.0.1:{ports['gateway']}"

            print("\n[1] idea_lecture_notes (4 fixture sources, inside budget)")
            run = client.post(
                gateway + "/validate",
                json=demo_payload(
                    "idea_lecture_notes",
                    "A study app that transcribes lecture recordings and summarises them by exam topic.",
                ),
            )
            run.raise_for_status()
            body = run.json()
            verdict = body.get("verdict") or {}
            print(f"    status={body['status']} fixture={body['fixture']} run_id={body['run_id']}")
            print(f"    verdict={verdict.get('verdict')} score={verdict.get('score')} "
                  f"confidence={verdict.get('confidence')} stability={verdict.get('stability')}")
            print(f"    gates={verdict.get('gates')}")
            if verdict.get("verdict") != "GO":
                failures.append(f"expected GO for idea_lecture_notes, got {verdict.get('verdict')}")
            if not body.get("fixture"):
                failures.append("fixture flag missing: a fixture response must say so")

            trace = client.get(f"http://127.0.0.1:{ports['agentops']}/runs/{body['run_id']}/trace")
            trace.raise_for_status()
            records = trace.json().get("records", [])
            print(f"    trace records={len(records)} (append-only JSONL)")
            if len(records) < 5:
                failures.append(f"expected at least 5 trace records, got {len(records)}")

            events = {event.get("step"): event for event in body.get("events", [])}
            rail = events.get("input_rail", {})
            sanitize = events.get("sanitize_evidence", {})
            print(f"    input_rail allowed={rail.get('allowed')} flags={rail.get('flags')}")
            print(
                "    sanitize_evidence "
                f"removed={sanitize.get('removed')} blocked={sanitize.get('blocked')} "
                f"is_data={sanitize.get('is_data')}"
            )
            if rail.get("allowed") is not True:
                failures.append("the demo idea should pass M12's input rail")
            if sanitize.get("is_data") is not True:
                failures.append("fetched evidence must be marked as data")

            print("\n[2] idea_thin_evidence (1 fixture source, must not guess)")
            thin = client.post(
                gateway + "/validate",
                json=demo_payload("idea_thin_evidence", "A tool with almost no evidence behind it."),
            )
            thin.raise_for_status()
            thin_body = thin.json()
            thin_verdict = thin_body.get("verdict") or {}
            print(f"    verdict={thin_verdict.get('verdict')} score={thin_verdict.get('score')} "
                  f"confidence={thin_verdict.get('confidence')}")
            print(f"    gates={thin_verdict.get('gates')}")
            print(f"    reasons={thin_verdict.get('reasons')}")
            if thin_verdict.get("verdict") != "INSUFFICIENT_EVIDENCE":
                failures.append(
                    "expected INSUFFICIENT_EVIDENCE for thin evidence, "
                    f"got {thin_verdict.get('verdict')}"
                )
            if (thin_verdict.get("gates") or {}).get("evidence") != "fail":
                failures.append("evidence gate should fail for a single source")

            print("\n[3] gateway serves the verdict-card UI")
            page = client.get(gateway + "/")
            page.raise_for_status()
            if "Idea Generator with Go / No-Go" not in page.text:
                failures.append("gateway did not serve the verdict-card UI")
            print(f"    GET / -> {len(page.text)} bytes of HTML")

        finally:
            client.close()
    finally:
        for server, thread in servers.values():
            server.should_exit = True
        for server, thread in servers.values():
            thread.join(timeout=5)

    print()
    if failures:
        print("FAIL")
        for item in failures:
            print("  -", item)
        return 1
    print("PASS: thin slice runs end to end (all data labelled FIXTURE)")
    print(f"traces written to {trace_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
