"""APScheduler adapter for the Scheduler port."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from job_hunter.domain.models import utcnow


class APSchedulerAdapter:
    def __init__(self) -> None:
        self._scheduler = AsyncIOScheduler()

    def schedule_interval(
        self, job_id: str, func: Callable[[], Awaitable[Any]], interval_seconds: float
    ) -> None:
        self._scheduler.add_job(
            func,
            trigger="interval",
            seconds=interval_seconds,
            id=job_id,
            replace_existing=True,
            max_instances=1,  # never overlap a job with itself
            coalesce=True,  # collapse missed runs into one
            next_run_time=utcnow(),  # run once immediately, then every interval
        )

    def start(self) -> None:
        self._scheduler.start()  # must be called with a running event loop

    async def shutdown(self) -> None:
        self._scheduler.shutdown(wait=False)
