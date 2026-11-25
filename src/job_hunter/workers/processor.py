"""Background worker: consume raw jobs and run them through the JobProcessor."""

from __future__ import annotations

import logging

from job_hunter.application.processing import JobProcessor
from job_hunter.domain.models import RawJob
from job_hunter.domain.ports import TOPIC_RAW_JOBS, MessageConsumer

logger = logging.getLogger(__name__)


async def run_processor_worker(consumer: MessageConsumer, processor: JobProcessor) -> None:
    """Runs until cancelled. One bad message must never kill the loop."""
    async for payload in consumer.subscribe(TOPIC_RAW_JOBS):
        try:
            await processor.process(RawJob.model_validate(payload))
        except Exception:
            # TODO: dead-letter the message instead of just logging it.
            logger.exception("Failed to process message: %r", payload)
