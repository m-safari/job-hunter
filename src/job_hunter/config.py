"""Application settings: defaults < config.toml < environment (JOB_HUNTER_*) < init args."""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

from job_hunter.domain.models import SourceConfig


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JOB_HUNTER_", toml_file="config.toml")

    log_level: str = "INFO"
    host: str = "127.0.0.1"
    port: int = 8000
    sources: list[SourceConfig] = Field(default_factory=list)
    # TODO: database_url, broker_url, ollama_url... as those integrations arrive.

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (init_settings, env_settings, TomlConfigSettingsSource(settings_cls))
