# Job Hunter

Modular job aggregation/search service: scheduled source plugins feed a normalization pipeline and HTTP API. Current implementation includes a mock crawler, in-memory bus/repositories, and standalone Jobvision search via MCP. 

## Stack

Python 3.11+ · FastAPI · Uvicorn · Pydantic · APScheduler · MCP

Runtime and dev dependencies are defined in `pyproject.toml` (`requirements*.txt` mirrors them). Tests use pytest, pytest-asyncio, and HTTPX; Ruff and mypy are configured for linting and typing.

## Run

```sh
python -m venv .venv && . .venv/bin/activate
python -m pip install -e ".[dev]"
test -f config.toml || cp config.example.toml config.toml
job-hunter
```

Defaults: `127.0.0.1:8000`. Configure sources and server settings in `config.toml`; environment overrides use the `JOB_HUNTER_` prefix. `/agents/search` launches `jobvision-mcp` via `uvx` (must be on `PATH`).

## API

Interactive schema: `/docs`.

```sh
curl http://127.0.0.1:8000/sources
curl -X POST http://127.0.0.1:8000/sources/mock-a/run
curl 'http://127.0.0.1:8000/jobs?limit=10'
curl -X POST http://127.0.0.1:8000/agents/search \
  -H 'Content-Type: application/json' \
  -d '{"keyword":"Python developer","city":"Toronto","limit":10}'
```

## Test

```sh
pytest
```
