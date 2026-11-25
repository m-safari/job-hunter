"""Shows the scheduler is independent of crawlers: a fake scheduler is enough."""

from collections.abc import Awaitable, Callable
from typing import Any

from job_hunter.application.crawl_service import CrawlService
from job_hunter.application.registry import SourceRegistry
from job_hunter.application.scheduling import schedule_sources
from job_hunter.domain.models import SourceConfig
from job_hunter.infrastructure.memory import InMemoryCrawlRunRepository, InMemoryMessageBus


class FakeScheduler:
    def __init__(self) -> None:
        self.jobs: dict[str, tuple[Callable[[], Awaitable[Any]], float]] = {}

    def schedule_interval(
        self, job_id: str, func: Callable[[], Awaitable[Any]], interval_seconds: float
    ) -> None:
        self.jobs[job_id] = (func, interval_seconds)

    def start(self) -> None: ...

    async def shutdown(self) -> None: ...


def test_only_enabled_sources_are_scheduled_with_their_interval() -> None:
    scheduler = FakeScheduler()
    service = CrawlService(SourceRegistry(), InMemoryMessageBus(), InMemoryCrawlRunRepository())
    configs = [
        SourceConfig(name="on", type="mock", interval_seconds=10),
        SourceConfig(name="off", type="mock", enabled=False),
    ]

    scheduled = schedule_sources(scheduler, service, configs)

    assert scheduled == ["crawl:on"]
    assert scheduler.jobs["crawl:on"][1] == 10
