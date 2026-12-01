"""End-to-end check of M7, without Docker.

Starts the real M7 service on a free localhost port and calls its three routes:

    GET  /niches                 -> labelled FIXTURE analysis (3 niches, 1 gap)
    GET  /niches/{id}/gaps       -> evidence ids for that niche
    POST /analyze                -> the real path for caller-supplied cards

Run:
    python scripts/niche_analysis_check.py

Exit code 0 = M7 works. Every card in the demo response is FIXTURE data and the
script prints that out loud so nobody mistakes it for real ingestion.
"""

from __future__ import annotations

import socket
import sys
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
        time.sleep(0.1)
    raise RuntimeError("M7 service did not start")


def main() -> int:
    import uvicorn

    from services.analyst.src.main import app

    port = free_port()
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    wait_started(server)
    base = f"http://127.0.0.1:{port}"
    print(f"  ready  analyst      :{port}  analysis rules m7@v1 loaded")

    failures: list[str] = []
    with httpx.Client(base_url=base, timeout=10.0) as client:
        response = client.get("/niches")
        response.raise_for_status()
        analysis = response.json()
        print(
            f"\n[1] GET /niches -> fixture={analysis['fixture']} "
            f"niches={len(analysis['niches'])} gaps={len(analysis['gaps'])}"
        )
        for niche in analysis["niches"]:
            months = list(niche["monthly_counts"])
            print(
                f"    {niche['name']}: cards={niche['total_cards']} "
                f"trend={niche['trend']} slope={niche['slope_per_month']} "
                f"months={months[0]}..{months[-1]}"
            )
        for gap in analysis["gaps"]:
            print(
                f"    gap {gap['gap_id']}: demand={gap['demand_count']} "
                f"supply={gap['supply_count']} evidence={gap['evidence_ids']}"
            )

        if analysis["fixture"] is not True:
            failures.append("GET /niches must say fixture=true")
        if len(analysis["niches"]) != 3:
            failures.append(f"expected 3 fixture niches, got {len(analysis['niches'])}")
        if {niche["trend"] for niche in analysis["niches"]} != {"rising", "flat", "saturated"}:
            failures.append("fixture should demonstrate rising, flat and saturated trends")
        if len(analysis["gaps"]) != 1 or analysis["gaps"][0]["demand_count"] != 5:
            failures.append("expected one gap with five recurring cards")

        gap_response = client.get("/niches/lecture-notes/gaps")
        gap_response.raise_for_status()
        print(f"\n[2] GET /niches/lecture-notes/gaps -> {len(gap_response.json())} gap(s)")
        if len(gap_response.json()) != 1:
            failures.append("lecture-notes should have exactly one gap")

        missing = client.get("/niches/not-a-niche/gaps")
        print(f"    GET /niches/not-a-niche/gaps -> {missing.status_code} (expected 404)")
        if missing.status_code != 404:
            failures.append("unknown niche should return 404")

        payload = {
            "cards": [
                {
                    "id": "check_1",
                    "name": "Check One",
                    "summary": "A note tool.",
                    "problem": "Students cannot search lecture recordings before an exam.",
                    "customer": "students",
                    "niche_tags": ["check-niche"],
                    "source": "check",
                    "url": "https://example.test/check/1",
                    "published_at": "2026-01-10",
                },
                {
                    "id": "check_2",
                    "name": "Check Two",
                    "summary": "A recorder.",
                    "problem": "Students cannot search lecture recordings before an exam.",
                    "customer": "students",
                    "niche_tags": ["check-niche"],
                    "source": "check",
                    "url": "https://example.test/check/2",
                    "published_at": "2026-02-10",
                },
            ]
        }
        real = client.post("/analyze", json=payload)
        real.raise_for_status()
        body = real.json()
        print(
            f"\n[3] POST /analyze -> fixture={body['fixture']} "
            f"niches={len(body['niches'])} gaps={len(body['gaps'])}"
        )
        if body["fixture"] is not False:
            failures.append("POST /analyze must say fixture=false")
        if body["niches"][0]["card_ids"] != ["check_1", "check_2"]:
            failures.append("POST /analyze did not use the caller's cards")
        if len(body["gaps"]) != 1 or body["gaps"][0]["demand_count"] != 2:
            failures.append("caller cards should produce one two-card gap")

    server.should_exit = True
    if failures:
        print("\nFAIL:")
        for failure in failures:
            print(f"  - {failure}")
        return 1

    print(
        "\nPASS: M7 clusters cards, builds monthly series and reports "
        "evidence-backed gaps (FIXTURE cards in the demo route)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
