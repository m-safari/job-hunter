"""Composition root: the ONLY place that chooses concrete implementations for ports.

To swap the database, broker or scheduler, change the lines here.
"""

from __future__ import annotations

from dataclasses import dataclass

from job_hunter.application.agents.job_search import JobSearchAgent, JobVisionAgent
from job_hunter.application.crawl_service import CrawlService
from job_hunter.application.processing import JobProcessor
from job_hunter.application.registry import SourceRegistry, default_registry, discover_sources
from job_hunter.config import Settings
from job_hunter.domain.ports import CrawlRunRepository, JobRepository, Scheduler
from job_hunter.infrastructure.jobvision_mcp import JobVisionMCPClient
from job_hunter.infrastructure.memory import (
    InMemoryCrawlRunRepository,
    InMemoryJobRepository,
    InMemoryMessageBus,
)
from job_hunter.infrastructure.scheduler import APSchedulerAdapter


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
    job_search_agent: JobSearchAgent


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
        job_search_agent=JobSearchAgent(JobVisionAgent(JobVisionMCPClient())),
    )
