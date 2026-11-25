"""Crawler plugin registry.

A plugin is any class whose constructor takes a `SourceConfig` and which satisfies
the `JobSource` protocol. It registers itself with `@register_source("type-name")`.
`discover_sources()` imports every module in `job_hunter.sources`, so adding a
crawler = adding one file there. No core file changes.
"""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable

from job_hunter.domain.models import SourceConfig
from job_hunter.domain.ports import JobSource

SourceFactory = Callable[[SourceConfig], JobSource]


class SourceRegistry:
    def __init__(self) -> None:
        self._factories: dict[str, SourceFactory] = {}

    def register(self, type_name: str) -> Callable[[SourceFactory], SourceFactory]:
        def decorator(factory: SourceFactory) -> SourceFactory:
            if type_name in self._factories:
                raise ValueError(f"Source type already registered: {type_name!r}")
            self._factories[type_name] = factory
            return factory

        return decorator

    def create(self, config: SourceConfig) -> JobSource:
        try:
            factory = self._factories[config.type]
        except KeyError:
            raise KeyError(
                f"Unknown source type {config.type!r}. Available: {self.available()}"
            ) from None
        return factory(config)

    def available(self) -> list[str]:
        return sorted(self._factories)


# Process-wide registry that plugins register against.
default_registry = SourceRegistry()
register_source = default_registry.register


def discover_sources(package: str = "job_hunter.sources") -> None:
    """Import every module in `package` so their @register_source decorators run."""
    pkg = importlib.import_module(package)
    for module in pkgutil.iter_modules(pkg.__path__):
        importlib.import_module(f"{package}.{module.name}")
    # TODO: also load third-party plugins via importlib.metadata entry points if needed.
