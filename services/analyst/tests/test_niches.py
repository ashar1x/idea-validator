"""Unit tests for M7 — clustering, monthly trends, gaps and the HTTP contract."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from schemas.models import IdeaCard
from services.analyst.src.main import app
from services.analyst.src.niches import (
    analyze_cards,
    analyze_fixture,
    load_fixture_cards,
)

client = TestClient(app)


def card(
    card_id: str,
    *,
    problem: str = "",
    summary: str = "",
    published_at: str = "2026-01-15",
    niche: str = "test-niche",
    source: str = "test",
) -> IdeaCard:
    return IdeaCard(
        id=card_id,
        name=f"Card {card_id}",
        summary=summary,
        problem=problem,
        customer="students",
        niche_tags=[niche],
        source=source,
        url=f"https://example.test/{card_id}",
        published_at=published_at,
    )


def test_fixture_clusters_into_three_named_niches() -> None:
    analysis = analyze_fixture()
    assert analysis.fixture is True
    assert "FIXTURE" in analysis.note
    assert analysis.config_version == "m7@v1"
    assert {niche.niche_id for niche in analysis.niches} == {
        "lecture-notes",
        "student-budgeting",
        "interview-prep",
    }
    assert {niche.name for niche in analysis.niches} == {
        "Lecture Notes",
        "Student Budgeting",
        "Interview Prep",
    }


def test_every_fixture_card_is_assigned_exactly_once() -> None:
    analysis = analyze_fixture()
    assigned = [card_id for niche in analysis.niches for card_id in niche.card_ids]
    expected = [card.id for card in load_fixture_cards()]
    assert sorted(assigned) == sorted(expected)
    assert len(assigned) == len(set(assigned)) == 23


def test_monthly_series_is_contiguous_and_counts_match() -> None:
    analysis = analyze_fixture()
    by_id = {niche.niche_id: niche for niche in analysis.niches}
    lecture = by_id["lecture-notes"]
    assert list(lecture.monthly_counts) == [
        "2026-06",
        "2026-07",
        "2026-08",
        "2026-09",
        "2026-10",
        "2026-11",
    ]
    assert lecture.monthly_counts["2026-11"] == 2
    assert sum(lecture.monthly_counts.values()) == lecture.total_cards

    for niche in analysis.niches:
        months = list(niche.monthly_counts)
        assert months == sorted(months)
        assert sum(niche.monthly_counts.values()) == niche.total_cards


def test_trends_cover_rising_flat_and_saturated() -> None:
    analysis = analyze_fixture()
    trends = {niche.niche_id: niche.trend for niche in analysis.niches}
    assert trends == {
        "lecture-notes": "rising",
        "student-budgeting": "flat",
        "interview-prep": "saturated",
    }


def test_lecture_gap_cites_recurring_cards_and_no_solution() -> None:
    analysis = analyze_fixture()
    assert len(analysis.gaps) == 1
    gap = analysis.gaps[0]
    assert gap.niche_id == "lecture-notes"
    assert gap.demand_count == 5
    assert gap.supply_count == 0
    assert gap.evidence_ids == [
        "card_ln_01",
        "card_ln_02",
        "card_ln_03",
        "card_ln_04",
        "card_ln_05",
    ]
    assert gap.opportunity == 5.0
    assert "search lecture recordings" in gap.statement
    assert gap.gap_id == "gap_lecture-notes_01"


def test_a_problem_with_a_matching_solution_is_not_a_gap() -> None:
    """The budget fixture repeats the same problem, but its cards solve it."""
    analysis = analyze_fixture()
    assert all(gap.niche_id != "student-budgeting" for gap in analysis.gaps)


def test_analysis_is_deterministic() -> None:
    first = analyze_cards(load_fixture_cards()).model_dump()
    second = analyze_cards(load_fixture_cards()).model_dump()
    assert first == second


def test_duplicate_card_ids_are_rejected() -> None:
    duplicate = card("same", problem="A recurring problem about lecture search")
    with pytest.raises(ValueError, match="unique"):
        analyze_cards([duplicate, duplicate])


def test_empty_input_returns_an_empty_analysis() -> None:
    analysis = analyze_cards([])
    assert analysis.niches == []
    assert analysis.gaps == []
    assert analysis.fixture is False


def test_repeated_problem_with_two_solutions_is_not_a_gap() -> None:
    demand = [
        card("d1", problem="Students cannot search lecture recordings before an exam."),
        card("d2", problem="Students cannot search lecture recordings before an exam."),
    ]
    solutions = [
        card("s1", summary="Search lecture recordings before an exam for students."),
        card("s2", summary="Search lecture recordings before an exam for students."),
    ]
    analysis = analyze_cards([*demand, *solutions], fixture=False)
    assert analysis.gaps == []


def test_get_niches_serves_labelled_fixture_output() -> None:
    response = client.get("/niches")
    assert response.status_code == 200
    body = response.json()
    assert body["fixture"] is True
    assert len(body["niches"]) == 3
    assert len(body["gaps"]) == 1


def test_post_analyze_uses_caller_cards() -> None:
    payload = {
        "cards": [
            card(
                "caller_1",
                problem="Students cannot search lecture recordings before an exam.",
                published_at="2026-02-10",
            ).model_dump(mode="json"),
            card(
                "caller_2",
                problem="Students cannot search lecture recordings before an exam.",
                published_at="2026-03-11",
            ).model_dump(mode="json"),
        ]
    }
    response = client.post("/analyze", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["fixture"] is False
    assert body["niches"][0]["card_ids"] == ["caller_1", "caller_2"]
    assert body["gaps"][0]["demand_count"] == 2


def test_post_analyze_rejects_an_empty_card_list() -> None:
    response = client.post("/analyze", json={"cards": []})
    assert response.status_code == 400


def test_gaps_endpoint_returns_only_that_niche_and_404s_otherwise() -> None:
    response = client.get("/niches/lecture-notes/gaps")
    assert response.status_code == 200
    assert [gap["gap_id"] for gap in response.json()] == ["gap_lecture-notes_01"]

    missing = client.get("/niches/does-not-exist/gaps")
    assert missing.status_code == 404
