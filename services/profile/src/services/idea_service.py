"""Idea history, version comparison and versioned verdict cache service."""

from __future__ import annotations

import json
from typing import Any

from schemas.models import DIMENSIONS, Profile, Verdict
from services.profile.src.cache import (
    VersionedCache,
    hash_payload,
    retrieval_cache_key,
    verdict_cache_key,
)
from services.profile.src.repositories.idea_repo import IdeaRepository
from services.profile.src.repositories.profile_repo import ProfileRepository


def _profile_fingerprint(profile: Profile) -> str:
    return hash_payload(json.dumps(profile.model_dump(mode="json"), sort_keys=True))


class IdeaService:
    def __init__(
        self,
        idea_repo: IdeaRepository,
        profile_repo: ProfileRepository,
        cache: VersionedCache,
    ) -> None:
        self.idea_repo = idea_repo
        self.profile_repo = profile_repo
        self.cache = cache

    def record_idea_verdict(
        self,
        *,
        idea_id: str,
        user_id: str,
        title: str,
        text: str,
        source: str,
        verdict: Verdict,
        profile: Profile,
    ) -> dict[str, Any]:
        ver_row = self.idea_repo.save_idea_version(
            idea_id=idea_id,
            user_id=user_id,
            title=title,
            source=source,
            text=text,
            version=verdict.version,
        )
        self.idea_repo.save_verdict(ver_row.id, verdict)
        rubric_v = verdict.versions.get("rubrics", "r5")
        engine_v = verdict.versions.get("engine", "m11@v1")
        key = verdict_cache_key(
            profile_id=profile.user_id,
            rubric_version=rubric_v,
            engine_version=engine_v,
            idea_hash=hash_payload(f"{idea_id}:{text}"),
            profile_version=_profile_fingerprint(profile),
        )
        self.cache.set_json(key, verdict.model_dump(mode="json"))
        return {"version_id": ver_row.id, "cache_key": key}

    def lookup_cached_verdict(
        self,
        *,
        idea_id: str,
        text: str,
        profile: Profile,
        rubric_version: str = "r5",
        engine_version: str = "m11@v1",
    ) -> dict[str, Any]:
        key = verdict_cache_key(
            profile_id=profile.user_id,
            rubric_version=rubric_version,
            engine_version=engine_version,
            idea_hash=hash_payload(f"{idea_id}:{text}"),
            profile_version=_profile_fingerprint(profile),
        )
        cached, hit = self.cache.get_json(key)
        return {"cache_hit": hit, "cache_key": key, "verdict": cached}

    def cache_retrieval(
        self,
        *,
        profile_id: str,
        rubric_version: str,
        query: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        key = retrieval_cache_key(profile_id, rubric_version, hash_payload(query))
        if payload is not None:
            self.cache.set_json(key, payload)
            return {"cache_hit": False, "cache_key": key, "payload": payload}
        cached, hit = self.cache.get_json(key)
        return {"cache_hit": hit, "cache_key": key, "payload": cached}

    def list_ideas(self, user_id: str | None = None) -> list[dict[str, Any]]:
        return self.idea_repo.list_ideas(user_id=user_id)

    def get_versions(self, idea_id: str) -> list[dict[str, Any]]:
        return self.idea_repo.get_versions(idea_id)

    def compare_ideas(self, left_id: str, right_id: str) -> dict[str, Any]:
        left_versions = self.idea_repo.get_versions(left_id)
        right_versions = self.idea_repo.get_versions(right_id)
        left_v = (left_versions[-1].get("verdict") if left_versions else None) or {}
        right_v = (right_versions[-1].get("verdict") if right_versions else None) or {}

        left_scores = {item["dimension"]: item["score"] for item in left_v.get("scores", [])}
        right_scores = {item["dimension"]: item["score"] for item in right_v.get("scores", [])}
        dimensions = {
            dim: {
                "left": left_scores.get(dim),
                "right": right_scores.get(dim),
                "delta": (
                    round(float(left_scores[dim]) - float(right_scores[dim]), 2)
                    if dim in left_scores and dim in right_scores
                    else None
                ),
            }
            for dim in DIMENSIONS
        }
        return {
            "left": {"idea_id": left_id, "verdict": left_v.get("verdict"), "score": left_v.get("score")},
            "right": {"idea_id": right_id, "verdict": right_v.get("verdict"), "score": right_v.get("score")},
            "dimensions": dimensions,
        }
