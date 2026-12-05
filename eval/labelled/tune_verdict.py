"""Build & evaluate M11 Verdict tuning set (Guide Section 10) with before/after confusion matrices."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from schemas.models import DimensionScore, GateInputs, Profile, VerdictRequest  # noqa: E402
from services.verdict.src.engine import evaluate  # noqa: E402

LABELS_ORDER = ["GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"]
OUT_JSONL = Path(__file__).resolve().parent / "ideas.jsonl"
OUT_MD = Path(__file__).resolve().parent / "tuning_report.md"


def _make_row(
    idea_id: str,
    expected: str,
    goal: str,
    scores: tuple[float, float, float, float, float, float],
    *,
    sources: int = 4,
    platforms: int = 3,
    est_hours: float = 60.0,
    avail_hours: tuple[float, float, int] = (10.0, 12.0, 1),
    conf: float = 0.85,
    risk_blocker: str | None = None,
    duplicate_product: str | None = None,
) -> dict[str, Any]:
    dims = ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]
    return {
        "idea_id": idea_id,
        "expected": expected,
        "request": {
            "idea_id": idea_id,
            "version": 1,
            "run_id": f"eval_{idea_id}",
            "profile": Profile(
                user_id="u_eval",
                skills=["python", "react"],
                hours_per_week=avail_hours[0],
                weeks_available=avail_hours[1],
                team_size=avail_hours[2],
                compute="laptop",
                goal=goal,  # type: ignore[arg-type]
                interests=["education"],
            ).model_dump(mode="json"),
            "scores": [
                DimensionScore(
                    dimension=d,
                    score=s,
                    confidence=conf,
                    evidence_ids=[f"card_{idea_id}#c0"],
                ).model_dump(mode="json")
                for d, s in zip(dims, scores, strict=True)
            ],
            "gates_input": GateInputs(
                sources=sources,
                platforms=platforms,
                estimated_hours=est_hours,
                risk_blocker=risk_blocker,
                duplicate_product=duplicate_product,
            ).model_dump(mode="json"),
        },
    }


def build_labelled_set() -> list[dict[str, Any]]:
    rows = [
        # 6 GO cases (scores 70.5–88.0, all gates pass)
        _make_row("lbl_01", "GO", "portfolio", (3.5, 3.0, 3.5, 4.0, 3.5, 4.5)),
        _make_row("lbl_02", "GO", "startup", (4.5, 3.5, 4.0, 4.0, 4.0, 3.0)),
        _make_row("lbl_03", "GO", "course_project", (3.0, 3.0, 3.5, 4.5, 4.0, 4.5)),
        _make_row("lbl_04", "GO", "portfolio", (4.0, 3.0, 3.5, 3.5, 3.5, 4.0)),
        _make_row("lbl_05", "GO", "startup", (4.0, 3.5, 3.5, 3.5, 4.0, 3.0)),
        _make_row("lbl_06", "GO", "portfolio", (3.5, 2.0, 3.0, 4.0, 3.5, 4.5)),  # worked example 70.5
        # 6 PIVOT cases (either 50<=score<70 OR floor breach <1.5)
        _make_row("lbl_07", "PIVOT", "portfolio", (3.0, 2.5, 2.5, 3.0, 3.0, 3.5)),
        _make_row("lbl_08", "PIVOT", "startup", (3.5, 2.0, 2.5, 3.0, 3.0, 3.5)),
        _make_row("lbl_09", "PIVOT", "portfolio", (4.5, 1.0, 4.0, 4.5, 4.0, 4.5)),  # high avg but floor=1.0
        _make_row("lbl_10", "PIVOT", "course_project", (2.5, 2.5, 2.5, 3.0, 3.0, 3.5)),
        _make_row("lbl_11", "PIVOT", "startup", (3.0, 3.0, 1.0, 4.5, 4.5, 4.0)),    # differentiation floor breach
        _make_row("lbl_12", "PIVOT", "portfolio", (3.5, 1.5, 3.0, 3.5, 3.0, 4.0)),
        # 6 NO-GO cases (score < 50 or feasibility/risk/duplicate gate fail)
        _make_row("lbl_13", "NO-GO", "portfolio", (2.0, 2.0, 2.0, 2.5, 2.5, 2.5)),  # score 46.0 (<50)
        _make_row("lbl_14", "NO-GO", "startup", (2.0, 2.0, 2.0, 2.5, 2.5, 2.5)),
        _make_row("lbl_15", "NO-GO", "portfolio", (4.5, 4.0, 4.0, 4.0, 4.0, 4.5), est_hours=240.0),  # hours fail
        _make_row("lbl_16", "NO-GO", "startup", (4.0, 4.0, 4.0, 4.0, 1.0, 4.0), risk_blocker="No consent for student data"),
        _make_row("lbl_17", "NO-GO", "portfolio", (4.0, 3.5, 2.0, 4.0, 4.0, 4.0), duplicate_product="Notion"),
        _make_row("lbl_18", "NO-GO", "course_project", (2.0, 2.0, 2.0, 2.5, 2.5, 2.5)),
        # 6 INSUFFICIENT_EVIDENCE cases (sources<3 or platforms<2 or confidence<0.5)
        _make_row("lbl_19", "INSUFFICIENT_EVIDENCE", "portfolio", (3.5, 3.5, 3.5, 4.0, 4.0, 4.0), sources=1, platforms=1),
        _make_row("lbl_20", "INSUFFICIENT_EVIDENCE", "startup", (4.0, 3.5, 3.5, 4.0, 4.0, 4.0), sources=2, platforms=2),
        _make_row("lbl_21", "INSUFFICIENT_EVIDENCE", "portfolio", (3.5, 3.5, 3.5, 4.0, 4.0, 4.0), sources=4, platforms=1),
        _make_row("lbl_22", "INSUFFICIENT_EVIDENCE", "course_project", (3.5, 3.5, 3.5, 4.0, 4.0, 4.0), sources=3, platforms=2, conf=0.2),
        _make_row("lbl_23", "INSUFFICIENT_EVIDENCE", "startup", (4.0, 4.0, 4.0, 4.0, 4.0, 4.0), sources=0, platforms=0),
        _make_row("lbl_24", "INSUFFICIENT_EVIDENCE", "portfolio", (3.0, 3.0, 3.0, 3.5, 3.5, 3.5), sources=3, platforms=2, conf=0.25),
    ]
    OUT_JSONL.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return rows


def confusion_matrix(rows: list[dict[str, Any]], config: dict[str, Any]) -> tuple[float, dict[str, dict[str, int]]]:
    mat = {actual: {pred: 0 for pred in LABELS_ORDER} for actual in LABELS_ORDER}
    correct = 0
    for row in rows:
        req = VerdictRequest(**row["request"])
        pred = evaluate(req, config).verdict
        actual = row["expected"]
        mat[actual][pred] += 1
        if pred == actual:
            correct += 1
    return round(correct / max(1, len(rows)), 4), mat


def _format_matrix(title: str, acc: float, mat: dict[str, dict[str, int]]) -> list[str]:
    lines = [f"### {title} (Accuracy = {acc * 100:.1f}%)", ""]
    lines.append("| Actual \\ Predicted | GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE |")
    lines.append("|:--|:--|:--|:--|:--|")
    for actual in LABELS_ORDER:
        row_cells = " | ".join(str(mat[actual][pred]) for pred in LABELS_ORDER)
        lines.append(f"| **{actual}** | {row_cells} |")
    lines.append("")
    return lines


def main() -> int:
    rows = build_labelled_set()
    tuned_cfg = yaml.safe_load((ROOT / "config" / "verdict.yaml").read_text(encoding="utf-8"))
    # Baseline pre-tuning config (stricter T_go=76, looser T_no=45, lower floor=0.8)
    before_cfg = {
        **tuned_cfg,
        "thresholds": {"T_go": 76, "T_no": 45, "floor": 0.8},
    }
    acc_before, mat_before = confusion_matrix(rows, before_cfg)
    acc_after, mat_after = confusion_matrix(rows, tuned_cfg)

    lines = [
        "# M11 Verdict Threshold Tuning Report",
        "",
        f"Evaluated on {len(rows)} hand-labelled ideas in `eval/labelled/ideas.jsonl` (6 per verdict class).",
        "- **Before tuning:** `T_go = 76`, `T_no = 45`, `floor = 0.8`",
        f"- **After tuning (`config/verdict.yaml`):** `T_go = {tuned_cfg['thresholds']['T_go']}`, "
        f"`T_no = {tuned_cfg['thresholds']['T_no']}`, `floor = {tuned_cfg['thresholds']['floor']}`",
        "",
        *_format_matrix("Before tuning", acc_before, mat_before),
        *_format_matrix("After tuning", acc_after, mat_after),
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(OUT_MD.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
