"""Processing pipeline skeleton: RawJob -> Job.

The normalization below is a deliberately naive stand-in so the skeleton works
end to end. Replacing it is your first design exercise (docs/ARCHITECTURE.md, decision 1).
"""

from __future__ import annotations

import logging

from job_hunter.domain.models import Job, RawJob, RemotePolicy
from job_hunter.domain.ports import JobRepository

logger = logging.getLogger(__name__)


class JobProcessor:
    def __init__(self, repository: JobRepository) -> None:
        self._repository = repository

    async def process(self, raw: RawJob) -> Job | None:
        """Process one raw job. Must be idempotent: messages can be delivered twice."""
        job = self._normalize(raw)  # 2. normalization
        if job is None:  # 3. validation/cleaning (TODO: real rules)
            logger.warning("Dropping invalid job %s/%s", raw.source, raw.external_id)
            return None
        # TODO 4. cross-source duplicate detection (same job on two sites)
        await self._repository.upsert(job)  # 5. persistence (idempotent per source+external_id)
        # TODO 6. publish "jobs.stored" for indexing / embedding
        # TODO 7. match against JobPreferences
        return job

    def _normalize(self, raw: RawJob) -> Job | None:
        p = raw.payload
        if not p.get("title") or not p.get("company"):
            return None
        return Job(
            source=raw.source,
            external_id=raw.external_id,
            title=str(p["title"]).strip(),
            company=str(p["company"]).strip(),
            url=p.get("url"),
            location=p.get("location"),
            remote_policy=RemotePolicy(p.get("remote_policy", "unknown")),
            skills=list(p.get("skills", [])),
            description=p.get("description", ""),
            collected_at=raw.fetched_at,
        )
