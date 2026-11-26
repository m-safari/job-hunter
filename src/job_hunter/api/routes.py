"""Thin HTTP adapter. No business logic here.

TODO (as you build them): GET/PUT /preferences, PATCH /jobs/{id}/state,
/recommendations, POST/PUT /sources (persisted configs), job filters.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints

from job_hunter.container import Container
from job_hunter.domain.models import CrawlRun, Job
from job_hunter.infrastructure.jobvision_mcp import JobVisionMCPError

router = APIRouter()


def get_container(request: Request) -> Container:
    container: Container = request.app.state.container
    return container


Deps = Annotated[Container, Depends(get_container)]


class JobSearchRequest(BaseModel):
    keyword: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    city: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    limit: int = Field(default=10, ge=1, le=30)


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/sources")
async def list_sources(c: Deps) -> dict[str, Any]:
    return {
        "configured": c.settings.sources,
        "available_types": c.registry.available(),
    }


@router.post("/sources/{name}/run")
async def run_source_now(name: str, c: Deps) -> CrawlRun:
    config = next((s for s in c.settings.sources if s.name == name), None)
    if config is None:
        raise HTTPException(status_code=404, detail=f"Unknown source: {name}")
    return await c.crawl_service.run_source(config)


@router.get("/runs")
async def list_runs(c: Deps, source: str | None = None, limit: int = 50) -> list[CrawlRun]:
    return await c.runs.list_recent(limit=limit, source=source)


@router.get("/jobs")
async def list_jobs(c: Deps, limit: int = 50, offset: int = 0) -> list[Job]:
    return await c.jobs.list_jobs(limit=limit, offset=offset)


@router.post("/agents/search")
async def search_jobs(request: JobSearchRequest, c: Deps) -> dict[str, Any]:
    try:
        return await c.job_search_agent.search_jobs(
            request.keyword, city=request.city, limit=request.limit
        )
    except JobVisionMCPError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

