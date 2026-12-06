"""Alembic migration and persistence tests for M2 Profile, Session and Cache."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from schemas.models import Profile
from services.profile.src.db import DatabaseManager
from services.profile.src.repositories import ProfileRepository

SERVICE_DIR = Path(__file__).resolve().parents[1]


def test_alembic_upgrade_creates_all_guide_tables(tmp_path: Path) -> None:
    db_file = tmp_path / "migrated.db"
    cfg = Config(str(SERVICE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(SERVICE_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")

    command.upgrade(cfg, "head")

    db = DatabaseManager(database_url=f"sqlite:///{db_file}")
    try:
        tables = set(inspect(db.engine).get_table_names())
    finally:
        db.dispose()

    expected = {
        "users",
        "profiles",
        "ideas",
        "idea_versions",
        "verdicts",
        "dimension_scores",
        "approvals",
        "traces_index",
        "conversations",
        "cards",
        "card_sources",
        "niches",
        "niche_stats",
        "ingestion_runs",
    }
    assert expected.issubset(tables)


def test_profile_survives_restart(tmp_path: Path) -> None:
    db_file = tmp_path / "restart.db"
    url = f"sqlite:///{db_file}"

    first = DatabaseManager(database_url=url)
    first.create_all()
    repo1 = ProfileRepository(first)
    saved = Profile(
        user_id="u_aun",
        skills=["python", "docker", "fastapi"],
        hours_per_week=14,
        weeks_available=10,
        team_size=2,
        compute="free_gpu",
        goal="portfolio",
        interests=["devtools", "education"],
    )
    repo1.upsert_profile(saved)
    first.dispose()

    second = DatabaseManager(database_url=url)
    try:
        repo2 = ProfileRepository(second)
        loaded = repo2.get_profile("u_aun")
    finally:
        second.dispose()

    assert loaded == saved
