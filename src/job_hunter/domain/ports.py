"""Ports: the interfaces the core depends on. Implementations live elsewhere.

Deliberately NOT here yet (add with their first real implementation):
JobSearchService, JobMatcher, EmbeddingProvider. See docs/ARCHITECTURE.md.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any, Protocol

from job_hunter.domain.models import CrawlRun, Job, RawJob

TOPIC_RAW_JOBS = "jobs.raw"


class JobSearchSource(Protocol):
    """A platform adapter that can search for currently open jobs."""

    async def search_jobs(
        self, keyword: str, city: str | None, limit: int
    ) -> dict[str, Any]: ...


class JobSource(Protocol):
    """A crawler plugin. Owns pagination, rate limiting and transient-error handling."""

    def fetch(self) -> AsyncIterator[RawJob]:
        """Yield postings as they are found (implement as an `async def` generator)."""
        ...


class JobRepository(Protocol):
    async def upsert(self, job: Job) -> bool:
        """Insert or update by `job.id`. Return True if the job was new."""
        ...

    async def get(self, job_id: str) -> Job | None: ...

    async def list_jobs(self, limit: int = 50, offset: int = 0) -> list[Job]:
        # TODO: replace with a filter object once matching/search is designed.
        ...


class CrawlRunRepository(Protocol):
    async def save(self, run: CrawlRun) -> None:
        """Insert or update by `run.id`."""
        ...

    async def list_recent(self, limit: int = 50, source: str | None = None) -> list[CrawlRun]: ...


class MessagePublisher(Protocol):
    async def publish(self, topic: str, payload: dict[str, Any]) -> None: ...


class MessageConsumer(Protocol):
    def subscribe(self, topic: str) -> AsyncIterator[dict[str, Any]]:
        """Yield messages forever (implement as an `async def` generator)."""
        ...


class Scheduler(Protocol):
    """Runs opaque async callables on an interval, never overlapping a job with itself."""

    def schedule_interval(
        self, job_id: str, func: Callable[[], Awaitable[Any]], interval_seconds: float
    ) -> None: ...

    def start(self) -> None: ...

    async def shutdown(self) -> None: ...
