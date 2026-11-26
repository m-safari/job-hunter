"""Simple job-search orchestrator and its Jobvision subagent."""

from __future__ import annotations

from typing import Any

from job_hunter.domain.ports import JobSearchSource


class JobVisionAgent:
    def __init__(self, client: JobSearchSource) -> None:
        self._client = client

    async def search_jobs(
        self, keyword: str, city: str | None = None, limit: int = 200
    ) -> dict[str, Any]:
        return await self._client.search_jobs(keyword, city=city, limit=limit)


class JobSearchAgent:
    """Route a job search request to the available platform subagent."""

    def __init__(self, jobvision: JobVisionAgent) -> None:
        self._jobvision = jobvision

    async def search_jobs(
        self, keyword: str, city: str | None = None, limit: int = 200
    ) -> dict[str, Any]:
        return await self._jobvision.search_jobs(keyword, city=city, limit=limit)
