"""The registry is what makes crawlers pluggable, so test it in isolation."""

from collections.abc import AsyncIterator

import pytest

from job_hunter.application.registry import SourceRegistry, default_registry, discover_sources
from job_hunter.domain.models import RawJob, SourceConfig


class DummySource:
    def __init__(self, config: SourceConfig) -> None:
        self.config = config

    async def fetch(self) -> AsyncIterator[RawJob]:
        yield RawJob(source=self.config.name, external_id="1", payload={})


def test_register_and_create() -> None:
    registry = SourceRegistry()
    registry.register("dummy")(DummySource)

    source = registry.create(SourceConfig(name="d1", type="dummy"))

    assert isinstance(source, DummySource)
    assert registry.available() == ["dummy"]


def test_duplicate_registration_fails() -> None:
    registry = SourceRegistry()
    registry.register("dummy")(DummySource)
    with pytest.raises(ValueError):
        registry.register("dummy")(DummySource)


def test_unknown_type_raises_helpful_error() -> None:
    with pytest.raises(KeyError, match="Unknown source type"):
        SourceRegistry().create(SourceConfig(name="x", type="nope"))


def test_discovery_finds_mock_plugin_without_core_changes() -> None:
    discover_sources()
    assert "mock" in default_registry.available()
