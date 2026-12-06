"""Tests for M11 verdict tuning set and confusion matrices."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from eval.labelled.tune_verdict import confusion_matrix

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def test_labelled_set_is_disjoint_from_finetune() -> None:
    labelled = [json.loads(line) for line in (HERE / "ideas.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(labelled) >= 24
    ft_path = ROOT / "eval" / "finetune" / "labels.jsonl"
    if ft_path.exists():
        ft_eval = [json.loads(line) for line in ft_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert {r["idea_id"] for r in labelled}.isdisjoint({r["idea_id"] for r in ft_eval})


def test_tuned_verdict_config_improves_over_baseline() -> None:
    labelled = [json.loads(line) for line in (HERE / "ideas.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    tuned = yaml.safe_load((ROOT / "config" / "verdict.yaml").read_text(encoding="utf-8"))
    before = {**tuned, "thresholds": {"T_go": 76, "T_no": 45, "floor": 0.8}}
    acc_before, _ = confusion_matrix(labelled, before)
    acc_after, _ = confusion_matrix(labelled, tuned)
    assert acc_after > acc_before
    assert acc_after >= 0.95
