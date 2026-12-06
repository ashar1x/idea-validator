"""M2 Profile, Session and Cache — layered FastAPI service."""

from __future__ import annotations

import logging
import time
from typing import Any

from fastapi import FastAPI, HTTPException

from services.profile.src.cache import VersionedCache
from services.profile.src.db import DatabaseManager
from services.profile.src.repositories import IdeaRepository, ProfileRepository
from services.profile.src.routes import build_auth_router, build_ideas_router, build_profiles_router
from services.profile.src.services import AuthService, IdeaService, ProfileService

logger = logging.getLogger(__name__)


def _create_tables_with_retry(db: DatabaseManager, attempts: int = 10, delay_s: float = 2.0) -> None:
    """Retry table initialization when backing database is still starting up."""
    for attempt in range(1, attempts + 1):
        try:
            db.create_all()
            return
        except Exception as exc:
            if attempt >= attempts or db.engine.dialect.name == "sqlite":
                raise
            logger.warning("Database not ready (attempt %d/%d): %s", attempt, attempts, exc)
            time.sleep(delay_s)


def create_app(
    database_url: str | None = None,
    redis_url: str | None = None,
    auto_create_tables: bool = True,
) -> FastAPI:
    db = DatabaseManager(database_url=database_url)
    if auto_create_tables:
        _create_tables_with_retry(db)
    cache = VersionedCache(redis_url=redis_url)

    profile_repo = ProfileRepository(db)
    idea_repo = IdeaRepository(db)

    auth_service = AuthService(profile_repo)
    profile_service = ProfileService(profile_repo, cache)
    idea_service = IdeaService(idea_repo, profile_repo, cache)

    application = FastAPI(title="M2 Profile, Session and Cache")
    application.state.db = db
    application.state.cache = cache
    application.state.requests = 0

    @application.middleware("http")
    async def count_requests(request: Any, call_next: Any) -> Any:
        application.state.requests += 1
        return await call_next(request)

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "M2 Profile, Session and Cache"}

    @application.get("/ready")
    def ready() -> dict[str, Any]:
        db_ok = db.is_reachable()
        cache_ok = cache.is_reachable()
        if not db_ok or not cache_ok:
            raise HTTPException(
                status_code=503,
                detail={"db_reachable": db_ok, "cache_reachable": cache_ok},
            )
        return {
            "status": "ready",
            "service": "M2 Profile, Session and Cache",
            "db_reachable": db_ok,
            "cache_backend": cache.backend,
        }

    @application.get("/metrics")
    def metrics() -> dict[str, Any]:
        stats = cache.stats()
        return {
            "service": "M2 Profile, Session and Cache",
            "requests": application.state.requests,
            "cache_hits": stats["hits"],
            "cache_misses": stats["misses"],
            "cache_hit_rate": stats["hit_rate"],
            "cache_backend": stats["backend"],
        }

    application.include_router(build_auth_router(auth_service))
    application.include_router(build_profiles_router(profile_service))
    application.include_router(build_ideas_router(idea_service, cache))
    return application


app: FastAPI = create_app()
