from job_hunter.application.processing import JobProcessor
from job_hunter.domain.models import RawJob
from job_hunter.infrastructure.memory import InMemoryJobRepository


def raw(external_id: str = "1", **payload: object) -> RawJob:
    base = {"title": "Dev", "company": "Acme"}
    return RawJob(source="s", external_id=external_id, payload={**base, **payload})


async def test_valid_raw_job_is_normalized_and_stored() -> None:
    repo = InMemoryJobRepository()

    job = await JobProcessor(repo).process(raw(remote_policy="remote"))

    assert job is not None and job.id == "s:1"
    assert await repo.get("s:1") == job


async def test_processing_is_idempotent() -> None:
    repo = InMemoryJobRepository()
    processor = JobProcessor(repo)

    await processor.process(raw())
    await processor.process(raw())  # duplicate delivery

    assert len(await repo.list_jobs()) == 1


async def test_invalid_job_is_dropped() -> None:
    repo = InMemoryJobRepository()

    assert await JobProcessor(repo).process(RawJob(source="s", external_id="9", payload={})) is None
    assert await repo.list_jobs() == []
