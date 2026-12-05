"""API and versioned cache-key isolation tests for M2."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from schemas.models import DIMENSIONS, DimensionScore, GateResults, Profile, Verdict
from services.profile.src.main import create_app


def _sample_verdict(idea_id: str, version: int = 1, rubric: str = "r5") -> Verdict:
    scores = [
        DimensionScore(
            dimension=dim,
            score=4.0,
            confidence=0.8,
            evidence_ids=["card_01#c0"],
            reason="Backed by retrieved evidence.",
            rubric_version=f"{dim}@v3",
            model="scorer-lora@v2",
        )
        for dim in DIMENSIONS
    ]
    return Verdict(
        idea_id=idea_id,
        version=version,
        run_id=f"run_{idea_id}_{version}",
        verdict="GO",
        stability="STABLE",
        score=80.0,
        confidence=0.82,
        gates=GateResults(evidence="pass", feasibility="pass", risk="pass", duplicate="pass"),
        weights={dim: 100.0 / 6 for dim in DIMENSIONS},
        thresholds={"T_go": 70.0, "T_no": 50.0, "floor": 1.5},
        scores=scores,
        versions={"engine": "m11@v1", "rubrics": rubric, "profile_weights": "w1"},
    )


def test_register_login_and_profile_roundtrip(tmp_path: Path) -> None:
    app = create_app(database_url=f"sqlite:///{tmp_path / 'api.db'}", redis_url="")
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    assert client.get("/ready").json()["db_reachable"] is True

    reg = client.post("/auth/register", json={"email": "aun@nu.edu.pk", "password": "secret-password"})
    assert reg.status_code == 200
    user_id = reg.json()["user_id"]

    login = client.post("/auth/login", json={"email": "aun@nu.edu.pk", "password": "secret-password"})
    assert login.status_code == 200
    assert login.json()["user_id"] == user_id

    bad = client.post("/auth/login", json={"email": "aun@nu.edu.pk", "password": "wrong"})
    assert bad.status_code == 401

    profile = Profile(
        user_id=user_id,
        skills=["python", "k8s"],
        hours_per_week=12,
        weeks_available=10,
        team_size=2,
        compute="free_gpu",
        goal="startup",
        interests=["devtools"],
    )
    put = client.put("/profile", json=profile.model_dump(mode="json"))
    assert put.status_code == 200
    got = client.get(f"/profile?user_id={user_id}")
    assert got.status_code == 200
    assert got.json()["skills"] == ["python", "k8s"]


def test_cache_keys_isolate_profiles_and_rubrics_and_expose_hits(tmp_path: Path) -> None:
    app = create_app(database_url=f"sqlite:///{tmp_path / 'cache.db'}", redis_url="")
    client = TestClient(app)

    p1 = Profile(user_id="u_1", skills=["python"], hours_per_week=10, weeks_available=12, goal="portfolio")
    p2 = Profile(user_id="u_2", skills=["rust"], hours_per_week=4, weeks_available=4, goal="startup")
    client.put("/profile", json=p1.model_dump(mode="json"))
    client.put("/profile", json=p2.model_dump(mode="json"))

    verdict = _sample_verdict("idea_x", version=1, rubric="r5")
    rec = client.post(
        "/ideas",
        json={
            "idea_id": "idea_x",
            "user_id": "u_1",
            "title": "Idea X",
            "text": "CLI profiler for FastAPI apps",
            "profile": p1.model_dump(mode="json"),
            "verdict": verdict.model_dump(mode="json"),
        },
    )
    assert rec.status_code == 200

    # Same profile + rubric -> cache hit visible
    hit = client.post(
        "/cache/verdict",
        json={
            "idea_id": "idea_x",
            "text": "CLI profiler for FastAPI apps",
            "profile": p1.model_dump(mode="json"),
            "rubric_version": "r5",
            "engine_version": "m11@v1",
        },
    )
    assert hit.json()["cache_hit"] is True
    assert "u_1" in hit.json()["cache_key"]
    assert "r5" in hit.json()["cache_key"]

    # Different rubric version -> cache miss (stale verdict never leaks)
    miss_rubric = client.post(
        "/cache/verdict",
        json={
            "idea_id": "idea_x",
            "text": "CLI profiler for FastAPI apps",
            "profile": p1.model_dump(mode="json"),
            "rubric_version": "r6",
            "engine_version": "m11@v1",
        },
    )
    assert miss_rubric.json()["cache_hit"] is False

    # Different profile -> cache miss
    miss_profile = client.post(
        "/cache/verdict",
        json={
            "idea_id": "idea_x",
            "text": "CLI profiler for FastAPI apps",
            "profile": p2.model_dump(mode="json"),
            "rubric_version": "r5",
            "engine_version": "m11@v1",
        },
    )
    assert miss_profile.json()["cache_hit"] is False

    # Editing profile invalidates existing verdict keys for u_1
    p1_updated = p1.model_copy(update={"hours_per_week": 20})
    upd = client.put("/profile", json=p1_updated.model_dump(mode="json"))
    assert upd.json()["cache_invalidated"] >= 1

    metrics = client.get("/metrics").json()
    assert metrics["cache_hits"] >= 1
    assert metrics["cache_misses"] >= 2


def test_idea_versions_and_compare(tmp_path: Path) -> None:
    app = create_app(database_url=f"sqlite:///{tmp_path / 'ideas.db'}", redis_url="")
    client = TestClient(app)
    p = Profile(user_id="u_cmp", skills=["python"], hours_per_week=10, weeks_available=12)
    client.put("/profile", json=p.model_dump(mode="json"))

    for idea_id, title in (("idea_a", "Idea A"), ("idea_b", "Idea B")):
        client.post(
            "/ideas",
            json={
                "idea_id": idea_id,
                "user_id": "u_cmp",
                "title": title,
                "text": title,
                "profile": p.model_dump(mode="json"),
                "verdict": _sample_verdict(idea_id).model_dump(mode="json"),
            },
        )

    cmp_res = client.get("/compare?left=idea_a&right=idea_b")
    assert cmp_res.status_code == 200
    assert set(cmp_res.json()["dimensions"]) == set(DIMENSIONS)
