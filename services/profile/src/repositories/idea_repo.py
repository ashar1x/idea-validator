"""Idea, version, verdict and conversation persistence repository."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from schemas.models import Verdict
from services.profile.src.db import DatabaseManager
from services.profile.src.orm import (
    ApprovalRow,
    DimensionScoreRow,
    IdeaRow,
    IdeaVersionRow,
    ProfileRow,
    TraceIndexRow,
    UserRow,
    VerdictRow,
)


class IdeaRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def save_idea_version(
        self,
        *,
        idea_id: str,
        user_id: str,
        title: str,
        source: str,
        text: str,
        version: int | None = None,
    ) -> IdeaVersionRow:
        with self.db.session() as session:
            if session.get(UserRow, user_id) is None:
                session.add(
                    UserRow(
                        id=user_id,
                        email=f"{user_id}@local.invalid",
                        password_hash="profile-only",
                    )
                )
                session.add(ProfileRow(user_id=user_id))
            idea = session.get(IdeaRow, idea_id)
            if idea is None:
                idea = IdeaRow(id=idea_id, user_id=user_id, title=title, source=source)
                session.add(idea)
            existing = list(
                session.scalars(
                    select(IdeaVersionRow)
                    .where(IdeaVersionRow.idea_id == idea_id)
                    .order_by(IdeaVersionRow.version)
                )
            )
            next_version = version if version is not None else (existing[-1].version + 1 if existing else 1)
            row = IdeaVersionRow(
                id=f"{idea_id}:v{next_version}",
                idea_id=idea_id,
                version=next_version,
                text=text,
            )
            session.add(row)
            return row

    def save_verdict(self, version_id: str, verdict: Verdict) -> VerdictRow:
        with self.db.session() as session:
            verdict_id = f"{version_id}:{verdict.run_id or 'run'}"
            existing = session.get(VerdictRow, verdict_id)
            if existing is not None:
                return existing
            row = VerdictRow(
                id=verdict_id,
                version_id=version_id,
                verdict=verdict.verdict,
                score=verdict.score,
                confidence=verdict.confidence,
                stability=verdict.stability,
                rubric_version=verdict.versions.get("rubrics", "r5"),
                engine_version=verdict.versions.get("engine", "m11@v1"),
                payload=verdict.model_dump(mode="json"),
            )
            session.add(row)
            for dim in verdict.scores:
                session.add(
                    DimensionScoreRow(
                        verdict_id=verdict_id,
                        dimension=dim.dimension,
                        score=dim.score,
                        confidence=dim.confidence,
                        evidence_ids=list(dim.evidence_ids),
                    )
                )
            return row

    def list_ideas(self, user_id: str | None = None) -> list[dict[str, Any]]:
        with self.db.session() as session:
            stmt = select(IdeaRow).order_by(IdeaRow.created_at.desc())
            if user_id:
                stmt = stmt.where(IdeaRow.user_id == user_id)
            ideas = list(session.scalars(stmt))
            results: list[dict[str, Any]] = []
            for idea in ideas:
                versions = list(
                    session.scalars(
                        select(IdeaVersionRow)
                        .where(IdeaVersionRow.idea_id == idea.id)
                        .order_by(IdeaVersionRow.version)
                    )
                )
                latest = versions[-1] if versions else None
                latest_verdict = (
                    session.scalar(
                        select(VerdictRow)
                        .where(VerdictRow.version_id == latest.id)
                        .order_by(VerdictRow.created_at.desc())
                    )
                    if latest
                    else None
                )
                results.append(
                    {
                        "idea_id": idea.id,
                        "user_id": idea.user_id,
                        "title": idea.title,
                        "source": idea.source,
                        "versions": len(versions),
                        "latest_verdict": latest_verdict.payload if latest_verdict else None,
                    }
                )
            return results

    def get_versions(self, idea_id: str) -> list[dict[str, Any]]:
        with self.db.session() as session:
            versions = list(
                session.scalars(
                    select(IdeaVersionRow)
                    .where(IdeaVersionRow.idea_id == idea_id)
                    .order_by(IdeaVersionRow.version)
                )
            )
            out: list[dict[str, Any]] = []
            for ver in versions:
                verdict = session.scalar(
                    select(VerdictRow)
                    .where(VerdictRow.version_id == ver.id)
                    .order_by(VerdictRow.created_at.desc())
                )
                out.append(
                    {
                        "version_id": ver.id,
                        "idea_id": ver.idea_id,
                        "version": ver.version,
                        "text": ver.text,
                        "verdict": verdict.payload if verdict else None,
                    }
                )
            return out

    def record_approval(self, run_id: str, action: str, decision: str) -> None:
        with self.db.session() as session:
            session.add(ApprovalRow(run_id=run_id, action=action, decision=decision))

    def index_trace(self, run_id: str, cost_usd: float, latency_ms: int, status: str) -> None:
        with self.db.session() as session:
            row = session.get(TraceIndexRow, run_id)
            if row is None:
                session.add(
                    TraceIndexRow(
                        run_id=run_id, cost_usd=cost_usd, latency_ms=latency_ms, status=status
                    )
                )
            else:
                row.cost_usd = cost_usd
                row.latency_ms = latency_ms
                row.status = status
