"""M4 Scout agents — HN, GitHub, Reddit; internet only through M5."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from services.scouts.src.client import ToolsGatewayClient
from services.scouts.src.runner import SOURCE_ALIASES, ConnectorFn, run_scouts


class ScoutRequest(BaseModel):
    sources: list[str] = Field(default_factory=lambda: ["hackernews", "github", "reddit"])
    limit_per_source: int = Field(default=10, ge=1, le=50)


def create_app(
    *,
    gateway: ToolsGatewayClient | None = None,
    connectors: dict[str, ConnectorFn] | None = None,
) -> FastAPI:
    tools_client = gateway or ToolsGatewayClient()
    application = FastAPI(title="M4 Scouts")
    metrics_state = {"runs": 0, "cards_fetched": 0, "source_errors": 0}

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "M4 Scouts"}

    @application.get("/ready")
    def ready() -> dict[str, str]:
        return {"status": "ready", "service": "M4 Scouts", "tools_url": tools_client.tools_url}

    @application.get("/metrics")
    def metrics() -> dict[str, Any]:
        return {"service": "M4 Scouts", **metrics_state}

    @application.post("/scout")
    def scout(request: ScoutRequest | None = None) -> dict[str, Any]:
        req = request or ScoutRequest()
        metrics_state["runs"] += 1
        result = run_scouts(
            tools_client,
            sources=req.sources,
            limit_per_source=req.limit_per_source,
            connectors=connectors,
        )
        metrics_state["cards_fetched"] += len(result.cards)
        metrics_state["source_errors"] += len(result.errors)
        return {
            "cards": [card.model_dump(mode="json") for card in result.cards],
            "counts_by_source": result.counts_by_source,
            "errors": result.errors,
        }

    @application.post("/scout/{source}")
    def scout_source(source: str, limit: int = 10) -> dict[str, Any]:
        canonical = SOURCE_ALIASES.get(source.lower(), source.lower())
        if canonical not in {"hackernews", "github", "reddit"}:
            raise HTTPException(status_code=404, detail=f"unknown source: {source}")
        return scout(ScoutRequest(sources=[canonical], limit_per_source=limit))

    return application


app: FastAPI = create_app()
