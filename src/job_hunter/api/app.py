"""FastAPI app. In this skeleton it also hosts the scheduler and the processing worker.

Later you can run the worker as its own process (`python -m ...`) once the bus is a real broker.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from job_hunter.api.routes import router
from job_hunter.application.scheduling import schedule_sources
from job_hunter.config import Settings
from job_hunter.container import build_container
from job_hunter.logging_config import configure_logging
from job_hunter.workers.processor import run_processor_worker


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)
    container = build_container(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        schedule_sources(container.scheduler, container.crawl_service, settings.sources)
        container.scheduler.start()
        worker = asyncio.create_task(run_processor_worker(container.bus, container.processor))
        try:
            yield
        finally:
            await container.scheduler.shutdown()
            worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await worker

    app = FastAPI(title="Job Hunter", lifespan=lifespan)
    app.state.container = container
    app.include_router(router)
    return app
