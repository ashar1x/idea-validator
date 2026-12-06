"""User and student profile persistence repository."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from schemas.models import Profile
from services.profile.src.db import DatabaseManager
from services.profile.src.orm import ProfileRow, UserRow


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ProfileRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def get_user_by_email(self, email: str) -> UserRow | None:
        with self.db.session() as session:
            return session.scalar(select(UserRow).where(UserRow.email == email))

    def get_user_by_id(self, user_id: str) -> UserRow | None:
        with self.db.session() as session:
            return session.get(UserRow, user_id)

    def create_user(self, user_id: str, email: str, password_hash: str) -> UserRow:
        with self.db.session() as session:
            row = UserRow(id=user_id, email=email, password_hash=password_hash)
            session.add(row)
            return row

    def get_profile(self, user_id: str) -> Profile | None:
        with self.db.session() as session:
            row = session.get(ProfileRow, user_id)
            if row is None:
                return None
            return Profile(
                user_id=row.user_id,
                skills=list(row.skills or []),
                hours_per_week=row.hours_per_week,
                weeks_available=row.weeks_available,
                team_size=row.team_size,
                compute=row.compute,  # type: ignore[arg-type]
                goal=row.goal,  # type: ignore[arg-type]
                interests=list(row.interests or []),
            )

    def upsert_profile(self, profile: Profile) -> Profile:
        with self.db.session() as session:
            if session.get(UserRow, profile.user_id) is None:
                session.add(
                    UserRow(
                        id=profile.user_id,
                        email=f"{profile.user_id}@local.invalid",
                        password_hash="profile-only",
                    )
                )
            row = session.get(ProfileRow, profile.user_id)
            if row is None:
                row = ProfileRow(user_id=profile.user_id)
                session.add(row)
            row.skills = list(profile.skills)
            row.hours_per_week = float(profile.hours_per_week)
            row.weeks_available = float(profile.weeks_available)
            row.team_size = int(profile.team_size)
            row.compute = profile.compute
            row.goal = profile.goal
            row.interests = list(profile.interests)
            row.updated_at = _utcnow()
        return profile
