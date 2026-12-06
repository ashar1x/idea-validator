"""Profile service enforcing schema validation and cache invalidation."""

from __future__ import annotations

import json

from schemas.models import Profile
from services.profile.src.cache import VersionedCache, hash_payload
from services.profile.src.repositories.profile_repo import ProfileRepository


class ProfileService:
    def __init__(self, repo: ProfileRepository, cache: VersionedCache) -> None:
        self.repo = repo
        self.cache = cache

    def get_profile(self, user_id: str) -> Profile | None:
        return self.repo.get_profile(user_id)

    def save_profile(self, profile: Profile) -> dict[str, object]:
        saved = self.repo.upsert_profile(profile)
        invalidated = self.cache.invalidate_prefix(f"verdict:{saved.user_id}:")
        invalidated += self.cache.invalidate_prefix(f"retrieval:{saved.user_id}:")
        return {
            "profile": saved.model_dump(mode="json"),
            "profile_fingerprint": hash_payload(json.dumps(saved.model_dump(mode="json"), sort_keys=True)),
            "cache_invalidated": invalidated,
        }
