"""CLI entrypoint for scheduled Kubernetes CronJob scout runs."""

from __future__ import annotations

import argparse
import json
import sys

from services.scouts.src.client import ToolsGatewayClient
from services.scouts.src.runner import run_scouts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="M4 Scout CronJob runner")
    parser.add_argument("--source", action="append", default=[], help="Source (hn, github, reddit)")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args(argv)

    sources = args.source or ["hn", "github", "reddit"]
    result = run_scouts(ToolsGatewayClient(), sources=sources, limit_per_source=args.limit)
    summary = {
        "counts_by_source": result.counts_by_source,
        "errors": result.errors,
        "total_cards": len(result.cards),
    }
    print(json.dumps(summary))
    return 0 if result.cards or not result.errors else 1


if __name__ == "__main__":
    sys.exit(main())
