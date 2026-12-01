"""M7 Niche and Trend Analyst — deterministic clustering, trends and gaps.

Nothing here calls a model. Cards are grouped by TF-IDF cosine similarity, the
monthly card counts give a trend, and a gap is a recurring problem whose text is
not matched by any card's solution text in the same niche.

The rules are lexical and transparent. They are a first, defensible pass, not a
claim that the output is ground truth. All thresholds live in
``config/analyst.yaml`` and every response says whether it used fixture cards.
"""

from __future__ import annotations

import json
import math
import os
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from schemas.models import (
    IdeaCard,
    NicheAnalysisResponse,
    NicheGap,
    NicheSummary,
    TrendKind,
)

CONFIG_PATH = Path(
    os.getenv(
        "ANALYST_CONFIG",
        Path(__file__).resolve().parents[3] / "config" / "analyst.yaml",
    )
)
FIXTURE_PATH = Path(
    os.getenv(
        "ANALYST_FIXTURE",
        Path(__file__).resolve().parents[1] / "fixtures" / "cards.json",
    )
)

# Words that carry no niche signal. Kept explicit so the rule is visible in review.
STOPWORDS = frozenset(
    """a an and are as at be been before but by can could do does for from has have
    how in into is it its may might more most no not of on or other our over same
    should so some such than that the their them then there these they this those
    to too under up very was we were what when where which while who will with would
    you your""".split()
)

_WORD = re.compile(r"[a-z0-9]+")
_MONTH = re.compile(r"^(\d{4})-(\d{2})")

Config = dict[str, Any]


@lru_cache(maxsize=1)
def load_config() -> Config:
    with open(CONFIG_PATH, encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError("analyst config must be a mapping")
    return data


def load_fixture_cards() -> list[IdeaCard]:
    """Load the labelled fixture cards. Never presented as real ingestion."""
    with open(FIXTURE_PATH, encoding="utf-8") as fh:
        data = json.load(fh)
    return [IdeaCard(**item) for item in data.get("cards", [])]


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:40] or "niche"


def _tokens(text: str) -> list[str]:
    return [word for word in _WORD.findall(text.lower()) if len(word) >= 3 and word not in STOPWORDS]


def _terms(text: str) -> set[str]:
    return set(_tokens(text))


def _card_tokens(card: IdeaCard) -> list[str]:
    """Terms that describe a card. Tags are repeated because they are strong signals."""
    tokens: list[str] = []
    for part in (card.name, card.summary, card.problem, card.customer, card.text):
        tokens.extend(_tokens(part))
    for tag in card.niche_tags:
        tokens.extend([f"tag_{_slug(tag).replace('-', '_')}"] * 3)
    return tokens


def _tfidf(documents: list[list[str]]) -> list[dict[str, float]]:
    """Unit-normalised TF-IDF vectors, so cosine similarity is a dot product."""
    total = len(documents)
    document_frequency: Counter[str] = Counter()
    for tokens in documents:
        document_frequency.update(set(tokens))
    idf = {
        term: math.log((1 + total) / (1 + count)) + 1
        for term, count in document_frequency.items()
    }

    vectors: list[dict[str, float]] = []
    for tokens in documents:
        weighted = {term: count * idf[term] for term, count in Counter(tokens).items()}
        norm = math.sqrt(sum(value * value for value in weighted.values()))
        vectors.append({term: value / norm for term, value in weighted.items()} if norm else {})
    return vectors


def _cosine(left: dict[str, float], right: dict[str, float]) -> float:
    if len(left) > len(right):
        left, right = right, left
    return sum(value * right.get(term, 0.0) for term, value in left.items())


def _group_indices(vectors: list[dict[str, float]], threshold: float) -> list[list[int]]:
    """Union-find over a similarity graph. Deterministic because inputs are sorted."""
    parent = list(range(len(vectors)))

    def find(item: int) -> int:
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(left: int, right: int) -> None:
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    for left in range(len(vectors)):
        for right in range(left + 1, len(vectors)):
            if _cosine(vectors[left], vectors[right]) >= threshold:
                union(left, right)

    groups: dict[int, list[int]] = {}
    for index in range(len(vectors)):
        groups.setdefault(find(index), []).append(index)
    return [sorted(group) for group in groups.values()]


def _month_of(card: IdeaCard) -> str | None:
    for value in (card.published_at, card.fetched_at):
        if not value:
            continue
        match = _MONTH.match(value)
        if match:
            return f"{match.group(1)}-{match.group(2)}"
    return None


def _month_series(cards: list[IdeaCard]) -> dict[str, int]:
    counts = Counter(month_key for card in cards if (month_key := _month_of(card)))
    if not counts:
        return {}

    start_year, start_month = (int(part) for part in min(counts).split("-"))
    end_year, end_month = (int(part) for part in max(counts).split("-"))
    series: dict[str, int] = {}
    year, month = start_year, start_month
    while (year, month) <= (end_year, end_month):
        key = f"{year:04d}-{month:02d}"
        series[key] = counts.get(key, 0)
        month += 1
        if month == 13:
            year, month = year + 1, 1
    return series


def _slope(series: dict[str, int]) -> float:
    values = list(series.values())
    if len(values) < 2:
        return 0.0
    xs = list(range(len(values)))
    mean_x = sum(xs) / len(xs)
    mean_y = sum(values) / len(values)
    numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, values, strict=True))
    denominator = sum((x - mean_x) ** 2 for x in xs)
    return round(numerator / denominator, 3) if denominator else 0.0


def _trend(total_cards: int, slope: float, config: Config) -> TrendKind:
    rising_at = float(config["trend"]["rising_slope_per_month"])
    saturated_at = int(config["trend"]["saturated_total_cards"])
    if slope >= rising_at:
        return "rising"
    if total_cards >= saturated_at:
        return "saturated"
    return "flat"


def _cluster_name(
    cards: list[IdeaCard], vectors: list[dict[str, float]], config: Config
) -> tuple[str, list[str]]:
    max_keywords = int(config["clustering"]["max_keywords"])
    tag_counts: Counter[str] = Counter()
    for card in cards:
        for tag in card.niche_tags:
            tag_counts[_slug(tag).replace("-", " ")] += 1

    keyword_scores: dict[str, float] = {}
    for vector in vectors:
        for term, value in vector.items():
            if not term.startswith("tag_"):
                keyword_scores[term] = keyword_scores.get(term, 0.0) + value
    keywords = [
        term
        for term, _ in sorted(keyword_scores.items(), key=lambda item: (-item[1], item[0]))[
            :max_keywords
        ]
    ]

    if tag_counts:
        tag, count = tag_counts.most_common(1)[0]
        if count >= max(2, (len(cards) + 1) // 2):
            return tag.title(), keywords
    if keywords:
        return " ".join(word.title() for word in keywords[:2]), keywords
    return f"Niche {cards[0].id}", keywords


def _gaps_for_cluster(
    niche_id: str,
    cards: list[IdeaCard],
    config: Config,
) -> list[NicheGap]:
    gap_config = config["gaps"]
    min_terms = int(gap_config["min_problem_terms"])
    problem_cards = [card for card in cards if len(_terms(card.problem)) >= min_terms]
    if len(problem_cards) < int(gap_config["min_demand_cards"]):
        return []

    # Repeated problems are matched on the same set of content terms. Word order
    # and punctuation are ignored; a paraphrase with extra words is a separate
    # key. That limit is deliberate: it never merges two different complaints.
    grouped: dict[tuple[str, ...], list[IdeaCard]] = {}
    for card in problem_cards:
        key = tuple(sorted(_terms(card.problem)))
        grouped.setdefault(key, []).append(card)

    gaps: list[NicheGap] = []
    for key in sorted(grouped):
        demand_cards = sorted(grouped[key], key=lambda card: card.id)
        if len(demand_cards) < int(gap_config["min_demand_cards"]):
            continue

        problem_terms = set(key)
        if not problem_terms:
            continue

        supply_count = 0
        for card in cards:
            solution_terms = _terms(" ".join([card.name, card.summary, " ".join(card.niche_tags)]))
            overlap = len(problem_terms & solution_terms) / len(problem_terms)
            if overlap >= float(gap_config["solution_overlap"]):
                supply_count += 1

        demand_count = len(demand_cards)
        if supply_count > demand_count * float(gap_config["max_supply_ratio"]):
            continue

        representative = sorted(demand_cards, key=lambda card: card.id)[0]
        statement = representative.problem.strip()[: int(gap_config["max_statement_chars"])]
        gaps.append(
            NicheGap(
                gap_id="",
                niche_id=niche_id,
                statement=statement,
                evidence_ids=sorted(card.id for card in demand_cards),
                demand_count=demand_count,
                supply_count=supply_count,
                opportunity=round(demand_count / (1 + supply_count), 3),
                reason=(
                    f"{demand_count} card(s) describe this problem; "
                    f"{supply_count} card(s) in the niche mention a matching solution"
                ),
            )
        )

    gaps.sort(key=lambda gap: (-gap.opportunity, gap.statement, tuple(gap.evidence_ids)))
    return [
        gap.model_copy(update={"gap_id": f"gap_{niche_id}_{index:02d}"})
        for index, gap in enumerate(gaps, start=1)
    ]


def analyze_cards(
    cards: list[IdeaCard],
    config: Config | None = None,
    fixture: bool = False,
    note: str = "",
) -> NicheAnalysisResponse:
    """Cluster cards, build monthly series and report evidence-backed gaps."""
    config = config or load_config()
    identifiers = [card.id for card in cards]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("card ids must be unique")
    if not cards:
        return NicheAnalysisResponse(
            fixture=fixture, note=note, config_version=str(config.get("version", ""))
        )

    ordered = sorted(cards, key=lambda card: card.id)
    vectors = _tfidf([_card_tokens(card) for card in ordered])
    groups = _group_indices(vectors, float(config["clustering"]["similarity_threshold"]))

    used_ids: set[str] = set()
    niches: list[NicheSummary] = []
    gaps: list[NicheGap] = []

    for group in groups:
        cluster_cards = [ordered[index] for index in group]
        cluster_vectors = [vectors[index] for index in group]
        name, keywords = _cluster_name(cluster_cards, cluster_vectors, config)

        niche_id = _slug(name)
        suffix = 2
        while niche_id in used_ids:
            niche_id = f"{_slug(name)}-{suffix}"
            suffix += 1
        used_ids.add(niche_id)

        series = _month_series(cluster_cards)
        slope = _slope(series)
        niches.append(
            NicheSummary(
                niche_id=niche_id,
                name=name,
                card_ids=[card.id for card in cluster_cards],
                keywords=keywords,
                sources=sorted({card.source for card in cluster_cards}),
                total_cards=len(cluster_cards),
                trend=_trend(len(cluster_cards), slope, config),
                slope_per_month=slope,
                monthly_counts=series,
            )
        )
        gaps.extend(_gaps_for_cluster(niche_id, cluster_cards, config))

    niches.sort(key=lambda niche: (-niche.total_cards, niche.niche_id))
    gaps.sort(key=lambda gap: (-gap.opportunity, gap.gap_id))
    return NicheAnalysisResponse(
        niches=niches,
        gaps=gaps,
        fixture=fixture,
        note=note,
        config_version=str(config.get("version", "")),
    )


def analyze_fixture() -> NicheAnalysisResponse:
    return analyze_cards(
        load_fixture_cards(),
        fixture=True,
        note="FIXTURE cards from services/analyst/fixtures/cards.json",
    )
