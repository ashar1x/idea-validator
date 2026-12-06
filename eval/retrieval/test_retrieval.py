"""Retrieval quality gate: 20 hand-written queries measured against real M6 KB."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import yaml

from services.kb.src.retriever import HybridKnowledgeBase

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONFIG = ROOT / "config" / "verdict.yaml"
SNAPSHOT = ROOT / "data" / "kb_snapshot.jsonl"


def measure_recall_at_5(
    kb: HybridKnowledgeBase,
    queries: list[dict],
    mode: Literal["bm25", "vector", "hybrid"],
) -> float:
    hits = 0
    for item in queries:
        results = kb.search(item["query"], limit=5, mode=mode)
        returned_cards = {r.card_id for r in results}
        if any(expected in returned_cards for expected in item["expected_cards"]):
            hits += 1
    return round(hits / len(queries), 4)


def test_query_set_has_at_least_twenty_queries() -> None:
    queries = json.loads((HERE / "queries.json").read_text(encoding="utf-8"))
    assert len(queries) >= 20
    assert len({q["id"] for q in queries}) == len(queries)


def test_recall_gate() -> None:
    baseline = json.loads((HERE / "baseline.json").read_text(encoding="utf-8"))
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    minimum = config["retrieval_gate"]["min_recall_at_5"]
    assert baseline["recall_at_5"] >= minimum, (
        f"recall@5 {baseline['recall_at_5']} below gate {minimum}"
    )


def test_live_hybrid_retrieval_beats_gate_and_preserves_card_ids() -> None:
    queries = json.loads((HERE / "queries.json").read_text(encoding="utf-8"))
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    minimum = config["retrieval_gate"]["min_recall_at_5"]

    kb = HybridKnowledgeBase(snapshot_path=SNAPSHOT)
    assert kb.card_count >= 1500

    hybrid_recall = measure_recall_at_5(kb, queries, "hybrid")
    bm25_recall = measure_recall_at_5(kb, queries, "bm25")
    vector_recall = measure_recall_at_5(kb, queries, "vector")

    assert hybrid_recall >= minimum, f"live hybrid recall@5 {hybrid_recall} < {minimum}"
    assert hybrid_recall >= min(bm25_recall, vector_recall)
    for item in queries:
        results = kb.search(item["query"], limit=5, mode="hybrid")
        assert all("#c" in r.evidence_id and r.evidence_id.startswith(r.card_id) for r in results)
