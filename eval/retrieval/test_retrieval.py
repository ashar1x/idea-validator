"""Retrieval quality gate: at least 20 hand-written queries and a measured baseline."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parents[1] / "config" / "verdict.yaml"


def test_query_set_has_at_least_twenty_queries():
    queries = json.loads((HERE / "queries.json").read_text(encoding="utf-8"))
    assert len(queries) >= 20
    assert len({q["id"] for q in queries}) == len(queries)


def test_recall_gate():
    baseline = json.loads((HERE / "baseline.json").read_text(encoding="utf-8"))
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    minimum = config["retrieval_gate"]["min_recall_at_5"]
    assert baseline["recall_at_5"] >= minimum, (
        f"recall@5 {baseline['recall_at_5']} below gate {minimum}"
    )
