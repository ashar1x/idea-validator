"""HTTP route handlers for M2 Profile, Session and Cache."""

from services.profile.src.routes.auth import build_auth_router
from services.profile.src.routes.ideas import build_ideas_router
from services.profile.src.routes.profiles import build_profiles_router

__all__ = ["build_auth_router", "build_ideas_router", "build_profiles_router"]
