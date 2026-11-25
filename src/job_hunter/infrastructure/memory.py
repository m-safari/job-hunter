"""In-memory stand-ins for the broker and repositories. Everything is lost on restart.

Replace each with a real adapter (Postgres, Redis/Kafka...) implementing the same port.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any

from job_hunter.domain.models import CrawlRun, Job


class InMemoryMessageBus:
    """Implements MessagePublisher and MessageConsumer. One queue per topic.

    Competing-consumer semantics: each message goes to exactly one subscriber.
    Only works inside a single process.
    """

    def __init__(self) -> None:
        self._queues: defaultdict[str, asyncio.Queue[dict[str, Any]]] = defaultdict(asyncio.Queue)

    async def publish(self, topic: str, payload: dict[str, Any]) -> None:
        await self._queues[topic].put(payload)

    async def subscribe(self, topic: str) -> AsyncIterator[dict[str, Any]]:
        queue = self._queues[topic]
        while True:
            yield await queue.get()


class InMemoryJobRepository:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}

    async def upsert(self, job: Job) -> bool:
        is_new = job.id not in self._jobs
        self._jobs[job.id] = job
        return is_new

    async def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    async def list_jobs(self, limit: int = 50, offset: int = 0) -> list[Job]:
        jobs = sorted(self._jobs.values(), key=lambda j: j.collected_at, reverse=True)
        return jobs[offset : offset + limit]


class InMemoryCrawlRunRepository:
    def __init__(self) -> None:
        self._runs: dict[str, CrawlRun] = {}

    async def save(self, run: CrawlRun) -> None:
        self._runs[run.id] = run.model_copy()

    async def list_recent(self, limit: int = 50, source: str | None = None) -> list[CrawlRun]:
        runs = [r for r in self._runs.values() if source is None or r.source == source]
        return sorted(runs, key=lambda r: r.started_at, reverse=True)[:limit]
