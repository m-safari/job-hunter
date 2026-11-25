from collections.abc import AsyncIterator

from job_hunter.application.crawl_service import CrawlService
from job_hunter.application.registry import SourceRegistry
from job_hunter.domain.models import RawJob, RunStatus, SourceConfig
from job_hunter.domain.ports import TOPIC_RAW_JOBS
from job_hunter.infrastructure.memory import InMemoryCrawlRunRepository, InMemoryMessageBus


class TwoJobsSource:
    def __init__(self, config: SourceConfig) -> None:
        self.name = config.name

    async def fetch(self) -> AsyncIterator[RawJob]:
        for i in range(2):
            yield RawJob(source=self.name, external_id=str(i), payload={"title": "t"})


class ExplodingSource:
    def __init__(self, config: SourceConfig) -> None:
        self.name = config.name

    async def fetch(self) -> AsyncIterator[RawJob]:
        yield RawJob(source=self.name, external_id="0", payload={})
        raise ConnectionError("site is down")


def make_service() -> tuple[CrawlService, InMemoryMessageBus, InMemoryCrawlRunRepository]:
    registry = SourceRegistry()
    registry.register("two")(TwoJobsSource)
    registry.register("boom")(ExplodingSource)
    bus, runs = InMemoryMessageBus(), InMemoryCrawlRunRepository()
    return CrawlService(registry, bus, runs), bus, runs


async def test_successful_run_publishes_jobs_and_records_history() -> None:
    service, bus, runs = make_service()

    run = await service.run_source(SourceConfig(name="a", type="two"))

    assert run.status == RunStatus.SUCCEEDED
    assert run.jobs_collected == 2
    assert run.duration_seconds is not None
    messages = bus.subscribe(TOPIC_RAW_JOBS)
    assert (await anext(messages))["external_id"] == "0"
    assert (await runs.list_recent())[0].status == RunStatus.SUCCEEDED


async def test_failing_source_is_recorded_not_raised() -> None:
    service, _, runs = make_service()

    run = await service.run_source(SourceConfig(name="b", type="boom"))

    assert run.status == RunStatus.FAILED
    assert run.jobs_collected == 1  # what was collected before the failure is kept
    assert run.error is not None and "site is down" in run.error
    assert (await runs.list_recent(source="b"))[0].status == RunStatus.FAILED


async def test_unknown_source_type_is_a_failed_run() -> None:
    service, _, _ = make_service()
    run = await service.run_source(SourceConfig(name="c", type="missing"))
    assert run.status == RunStatus.FAILED
