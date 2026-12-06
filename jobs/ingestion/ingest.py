"""CLI entrypoint for M6i repeatable card ingestion and freshness reporting."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from jobs.ingestion.pipeline import (
    build_freshness_report,
    ingest_cards,
    load_snapshot,
    write_snapshot,
)
from jobs.ingestion.seed_snapshot import generate_cards

DEFAULT_SNAPSHOT = Path("data/kb_snapshot.jsonl")
DEFAULT_FRESHNESS = Path("data/freshness_report.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="M6i repeatable KB card ingestion")
    parser.add_argument("--snapshot", type=Path, default=DEFAULT_SNAPSHOT)
    parser.add_argument("--freshness-out", type=Path, default=DEFAULT_FRESHNESS)
    parser.add_argument("--seed", action="store_true", help="Seed >=1550 cards if snapshot missing/incomplete")
    parser.add_argument("--freshness-check", action="store_true", help="Verify snapshot freshness & counts")
    args = parser.parse_args(argv)

    existing = load_snapshot(args.snapshot)
    incoming = generate_cards(1560) if args.seed or not existing else list(existing)

    merged, _chunks, stats = ingest_cards(incoming, existing=existing)
    if args.seed or not args.snapshot.exists() or stats.added > 0:
        write_snapshot(args.snapshot, merged)

    report = build_freshness_report(merged, stats)
    args.freshness_out.parent.mkdir(parents=True, exist_ok=True)
    args.freshness_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(report))
    if args.freshness_check and (stats.total_cards < 1500 or len(stats.by_source) < 3):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
