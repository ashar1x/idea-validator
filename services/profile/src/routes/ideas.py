"""Idea history, version comparison and versioned verdict cache routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query
from pydantic import BaseModel

from schemas.models import Profile, Verdict
from services.profile.src.cache import VersionedCache
from services.profile.src.services.idea_service import IdeaService


class RecordVerdictPayload(BaseModel):
    idea_id: str
    user_id: str
    title: str
    text: str
    source: str = "own"
    profile: Profile
    verdict: Verdict


class CacheLookupPayload(BaseModel):
    idea_id: str
    text: str
    profile: Profile
    rubric_version: str = "r5"
    engine_version: str = "m11@v1"


class InvalidatePayload(BaseModel):
    prefix: str = "verdict:"


def build_ideas_router(idea_service: IdeaService, cache: VersionedCache) -> APIRouter:
    router = APIRouter(tags=["ideas", "cache"])

    @router.post("/ideas")
    def record_idea(payload: RecordVerdictPayload) -> dict[str, Any]:
        return idea_service.record_idea_verdict(
            idea_id=payload.idea_id,
            user_id=payload.user_id,
            title=payload.title,
            text=payload.text,
            source=payload.source,
            verdict=payload.verdict,
            profile=payload.profile,
        )

    @router.get("/ideas")
    def list_ideas(user_id: str | None = Query(default=None)) -> dict[str, Any]:
        return {"items": idea_service.list_ideas(user_id=user_id)}

    @router.get("/ideas/{idea_id}/versions")
    def idea_versions(idea_id: str) -> dict[str, Any]:
        return {"idea_id": idea_id, "versions": idea_service.get_versions(idea_id)}

    @router.get("/compare")
    def compare(left: str = Query(...), right: str = Query(...)) -> dict[str, Any]:
        return idea_service.compare_ideas(left, right)

    @router.post("/cache/verdict")
    def cache_verdict(payload: CacheLookupPayload) -> dict[str, Any]:
        return idea_service.lookup_cached_verdict(
            idea_id=payload.idea_id,
            text=payload.text,
            profile=payload.profile,
            rubric_version=payload.rubric_version,
            engine_version=payload.engine_version,
        )

    @router.post("/cache/invalidate")
    def invalidate(payload: InvalidatePayload | None = None) -> dict[str, Any]:
        prefix = payload.prefix if payload is not None else "verdict:"
        removed = cache.invalidate_prefix(prefix)
        return {"prefix": prefix, "removed": removed}

    return router
