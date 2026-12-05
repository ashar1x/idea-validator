"""Dataset and evaluation tests for M10t fine-tuning pipeline."""

from __future__ import annotations

import json
from pathlib import Path

from schemas.models import DIMENSIONS

ROOT = Path(__file__).resolve().parents[2]


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_finetune_dataset_counts_and_idea_split() -> None:
    train_rows = _read_jsonl(ROOT / "data" / "finetune" / "train.jsonl")
    eval_rows = _read_jsonl(ROOT / "eval" / "finetune" / "labels.jsonl")

    total = len(train_rows) + len(eval_rows)
    assert total >= 300
    assert sum(1 for r in eval_rows if r.get("human_checked")) >= 60

    train_ideas = {r["idea_id"] for r in train_rows}
    eval_ideas = {r["idea_id"] for r in eval_rows}
    assert train_ideas.isdisjoint(eval_ideas), "idea leakage between train and eval!"

    dims_present = {r["dimension"] for r in train_rows + eval_rows}
    assert dims_present == set(DIMENSIONS)

    scores = [json.loads(r["messages"][-1]["content"])["score"] for r in train_rows + eval_rows]
    assert min(scores) <= 0.5
    assert max(scores) >= 4.5
