"""Composition root: the ONLY place that chooses concrete implementations for ports.

To swap the database, broker or scheduler, change the lines here.
"""

from __future__ import annotations

from dataclasses import dataclass

from jobfinder.application.crawl_service import CrawlService
from jobfinder.application.processing import JobProcessor
from jobfinder.application.registry import SourceRegistry, default_registry, discover_sources
from jobfinder.config import Settings
from jobfinder.domain.ports import CrawlRunRepository, JobRepository, Scheduler
from jobfinder.infrastructure.memory import (
    InMemoryCrawlRunRepository,
    InMemoryJobRepository,
    InMemoryMessageBus,
)
from jobfinder.infrastructure.scheduler import APSchedulerAdapter


@dataclass
class Container:
    settings: Settings
    registry: SourceRegistry
    bus: InMemoryMessageBus  # TODO: type as MessagePublisher + MessageConsumer when split
    jobs: JobRepository
    runs: CrawlRunRepository
    scheduler: Scheduler
    crawl_service: CrawlService
    processor: JobProcessor


def build_container(settings: Settings) -> Container:
    discover_sources()  # import plugins so they register themselves
    bus = InMemoryMessageBus()
    jobs = InMemoryJobRepository()
    runs = InMemoryCrawlRunRepository()
    return Container(
        settings=settings,
        registry=default_registry,
        bus=bus,
        jobs=jobs,
        runs=runs,
        scheduler=APSchedulerAdapter(),
        crawl_service=CrawlService(default_registry, bus, runs),
        processor=JobProcessor(jobs),
    )
