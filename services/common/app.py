"""Shared FastAPI boilerplate: every service exposes /health and /ready."""

from __future__ import annotations

from fastapi import FastAPI


def make_app(title: str, ready_note: str = "ok", add_metrics: bool = True) -> FastAPI:
    app = FastAPI(title=title)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "service": title}

    @app.get("/ready")
    def ready() -> dict:
        return {"status": "ready", "service": title, "note": ready_note}

    if add_metrics:

        @app.get("/metrics")
        def metrics() -> dict:
            return {"service": title, "requests": 0, "cache_hits": 0}

    return app


def stub(name: str) -> dict:
    """Placeholder response for steps not yet implemented in the thin slice."""
    return {"status": "stub", "module": name}
