"""Core domain models. No imports from the rest of the project."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field, computed_field


def utcnow() -> datetime:
    return datetime.now(UTC)


class RemotePolicy(StrEnum):
    ONSITE = "onsite"
    HYBRID = "hybrid"
    REMOTE = "remote"
    UNKNOWN = "unknown"


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    INTERNSHIP = "internship"
    UNKNOWN = "unknown"


class ExperienceLevel(StrEnum):
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"
    UNKNOWN = "unknown"


class RunStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class SourceConfig(BaseModel):
    """Configuration of one crawler *instance*. `type` picks the plugin."""

    name: str
    type: str
    enabled: bool = True
    interval_seconds: float = Field(default=3600, gt=0)
    options: dict[str, Any] = Field(default_factory=dict)  # plugin-specific


class RawJob(BaseModel):
    """What a crawler returns: minimally structured, source-specific."""

    source: str  # SourceConfig.name
    external_id: str  # the site's own identifier
    payload: dict[str, Any]
    fetched_at: datetime = Field(default_factory=utcnow)


class Job(BaseModel):
    """Normalized job posting: the common schema all sources are mapped to."""

    source: str
    external_id: str
    title: str
    company: str
    url: str | None = None
    location: str | None = None
    remote_policy: RemotePolicy = RemotePolicy.UNKNOWN
    employment_type: EmploymentType = EmploymentType.UNKNOWN
    experience_level: ExperienceLevel = ExperienceLevel.UNKNOWN
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str | None = None
    skills: list[str] = Field(default_factory=list)
    description: str = ""
    posted_at: datetime | None = None
    collected_at: datetime = Field(default_factory=utcnow)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def id(self) -> str:
        return f"{self.source}:{self.external_id}"


class JobPreferences(BaseModel):
    """User-configurable matching criteria. Empty/None means 'don't care'.

    TODO: used by the future JobMatcher; nothing consumes it yet.
    """

    keywords: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    remote_policies: list[RemotePolicy] = Field(default_factory=list)
    employment_types: list[EmploymentType] = Field(default_factory=list)
    experience_levels: list[ExperienceLevel] = Field(default_factory=list)
    min_salary: int | None = None
    max_age_days: int | None = None
    companies_include: list[str] = Field(default_factory=list)
    companies_exclude: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)


class CrawlRun(BaseModel):
    """History record of one crawler execution."""

    id: str = Field(default_factory=lambda: uuid4().hex)
    source: str
    status: RunStatus = RunStatus.RUNNING
    started_at: datetime = Field(default_factory=utcnow)
    finished_at: datetime | None = None
    jobs_collected: int = 0
    error: str | None = None

    @property
    def duration_seconds(self) -> float | None:
        if self.finished_at is None:
            return None
        return (self.finished_at - self.started_at).total_seconds()

    def finish(self, status: RunStatus, jobs_collected: int, error: str | None = None) -> None:
        self.status = status
        self.jobs_collected = jobs_collected
        self.error = error
        self.finished_at = utcnow()
