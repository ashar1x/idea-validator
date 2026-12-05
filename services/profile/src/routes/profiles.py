"""Profile CRUD routes: GET/PUT /profile."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from schemas.models import Profile
from services.profile.src.services.profile_service import ProfileService


def build_profiles_router(profile_service: ProfileService) -> APIRouter:
    router = APIRouter(tags=["profile"])

    @router.get("/profile")
    def get_profile(user_id: str = Query(default="u_demo")) -> dict[str, object]:
        profile = profile_service.get_profile(user_id)
        if profile is None:
            raise HTTPException(status_code=404, detail=f"profile not found: {user_id}")
        return profile.model_dump(mode="json")

    @router.put("/profile")
    def put_profile(profile: Profile) -> dict[str, object]:
        return profile_service.save_profile(profile)

    return router
