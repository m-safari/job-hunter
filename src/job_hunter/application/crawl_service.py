"""Ingestion: run one crawler and publish what it finds. Does NOT process jobs."""

from __future__ import annotations

import logging

from job_hunter.application.registry import SourceRegistry
from job_hunter.domain.models import CrawlRun, RunStatus, SourceConfig
from job_hunter.domain.ports import TOPIC_RAW_JOBS, CrawlRunRepository, MessagePublisher

logger = logging.getLogger(__name__)


class CrawlService:
    def __init__(
        self,
        registry: SourceRegistry,
        publisher: MessagePublisher,
        runs: CrawlRunRepository,
    ) -> None:
        self._registry = registry
        self._publisher = publisher
        self._runs = runs

    async def run_source(self, config: SourceConfig) -> CrawlRun:
        """Execute one crawl and record it. Never raises: failures become FAILED runs."""
        run = CrawlRun(source=config.name)
        await self._runs.save(run)
        collected = 0
        try:
            source = self._registry.create(config)
            async for raw in source.fetch():
                await self._publisher.publish(TOPIC_RAW_JOBS, raw.model_dump(mode="json"))
                collected += 1
            run.finish(RunStatus.SUCCEEDED, collected)
        except Exception as exc:
            # TODO: whole-run retry with backoff (see docs/ARCHITECTURE.md, decision 3).
            logger.exception("Crawl failed for source %s", config.name)
            run.finish(RunStatus.FAILED, collected, error=repr(exc))
        await self._runs.save(run)
        logger.info(
            "Crawl %s finished: %s, %d jobs, %.2fs",
            config.name,
            run.status,
            run.jobs_collected,
            run.duration_seconds or 0.0,
        )
        return run
