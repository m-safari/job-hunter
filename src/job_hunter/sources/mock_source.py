"""Example plugin: yields fake postings. Copy this file as a template for a real source."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from job_hunter.application.registry import register_source
from job_hunter.domain.models import RawJob, SourceConfig


@register_source("mock")
class MockJobSource:
    def __init__(self, config: SourceConfig) -> None:
        self._name = config.name
        self._pages = int(config.options.get("pages", 1))
        self._jobs_per_page = int(config.options.get("jobs_per_page", 3))

    async def fetch(self) -> AsyncIterator[RawJob]:
        # Real plugins: loop over pages here, honour rate limits (sleep between requests),
        # retry transient errors, and stop when the site has no more results.
        for page in range(self._pages):
            await asyncio.sleep(0)  # stands in for an HTTP request
            for i in range(self._jobs_per_page):
                n = page * self._jobs_per_page + i
                yield RawJob(
                    source=self._name,
                    external_id=f"mock-{n}",
                    payload={
                        "title": f"Python Developer #{n}",
                        "company": "Example Corp",
                        "location": "Remote",
                        "remote_policy": "remote",
                        "skills": ["python", "fastapi"],
                        "description": "A fake posting used to exercise the pipeline.",
                        "url": f"https://example.com/jobs/{n}",
                    },
                )
