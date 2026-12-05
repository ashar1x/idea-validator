"""Versioned YAML rubric loader and deterministic feature extractor for M10."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

from schemas.models import EvidenceItem, Profile

ROOT = Path(__file__).resolve().parents[3]
RUBRICS_DIR = Path(os.getenv("RUBRICS_DIR", ROOT / "rubrics"))
_WORD = re.compile(r"[a-z0-9]+")


def parse_rubric_name(rubric: str) -> tuple[str, int | None]:
    if "@" in rubric:
        dim, ver = rubric.split("@", 1)
        ver_num = int(ver.lstrip("v")) if ver.lstrip("v").isdigit() else None
        return dim.strip(), ver_num
    return rubric.strip(), None


def load_rubric(rubric: str, rubrics_dir: Path | None = None) -> dict[str, Any]:
    dim, _ver = parse_rubric_name(rubric)
    base = rubrics_dir or RUBRICS_DIR
    path = base / f"{dim}.yaml"
    if not path.exists():
        raise ValueError(f"unknown rubric dimension: {dim}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"invalid rubric YAML for {dim}")
    return data


def rubric_version_string(rubric_data: dict[str, Any]) -> str:
    dim = str(rubric_data.get("dimension", "unknown"))
    ver = rubric_data.get("version", 1)
    return f"{dim}@v{ver}"


def extract_features(
    *,
    dimension: str,
    idea: str,
    evidence: list[EvidenceItem],
    profile: Profile | None = None,
) -> dict[str, Any]:
    """Compute transparent numeric features passed alongside evidence to the scorer."""
    n_sources = len({e.url for e in evidence})
    n_platforms = len({e.source for e in evidence})
    complaint_hits = sum(
        1
        for e in evidence
        if any(w in e.quote.lower() for w in ("slow", "missing", "hard", "cannot", "fail", "broken", "expensive", "privacy"))
    )
    idea_terms = {w for w in _WORD.findall(idea.lower()) if len(w) >= 4}
    quote_terms = {w for e in evidence for w in _WORD.findall(e.quote.lower()) if len(w) >= 4}
    overlap = round(len(idea_terms & quote_terms) / max(1, len(idea_terms)), 3)

    features: dict[str, Any] = {
        "n_sources": n_sources,
        "n_platforms": n_platforms,
        "complaint_count": complaint_hits,
        "evidence_overlap": overlap,
    }
    if profile is not None:
        capacity = profile.hours_per_week * profile.weeks_available * profile.team_size
        skills = {s.lower() for s in profile.skills}
        interests = {i.lower() for i in profile.interests}
        features["available_hours"] = round(capacity, 1)
        features["skill_overlap"] = len(skills & idea_terms)
        features["interest_overlap"] = len(interests & idea_terms)
    if dimension == "risk":
        risk_words = ("scrape", "scraping", "gdpr", "hipaa", "copyright", "illegal", "piracy")
        features["risk_flags"] = sum(1 for w in risk_words if w in idea.lower())
    return features
