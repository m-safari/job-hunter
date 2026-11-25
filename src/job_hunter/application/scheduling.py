"""The only place that connects source configs to the scheduler.

The scheduler knows nothing about crawlers; it just receives async callables.
"""

from __future__ import annotations

from functools import partial

from job_hunter.application.crawl_service import CrawlService
from job_hunter.domain.models import SourceConfig
from job_hunter.domain.ports import Scheduler


def schedule_sources(
    scheduler: Scheduler, crawl_service: CrawlService, configs: list[SourceConfig]
) -> list[str]:
    """Schedule every enabled source. Returns the scheduled job ids."""
    scheduled: list[str] = []
    for config in configs:
        if not config.enabled:
            continue
        job_id = f"crawl:{config.name}"
        scheduler.schedule_interval(
            job_id, partial(crawl_service.run_source, config), config.interval_seconds
        )
        scheduled.append(job_id)
    return scheduled
