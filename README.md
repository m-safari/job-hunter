Job Hunter

A personal, modular job aggregation and recommendation assistant. This repository
is currently a **skeleton**: the architecture and extension points are in place, and a
mock crawler flows through the whole pipeline. Everything real is yours to build.

Full design, technology evaluation and decisions: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Architecture in 60 seconds

```
Scheduler ──► CrawlService ──► JobSource plugin        (ingestion)
                   │
                   ▼ publish "jobs.raw"
              Message bus
                   │
                   ▼ consume
          Processor worker ──► JobProcessor ──► JobRepository   (processing)
                                                     ▲
                                        FastAPI ─────┘
```

- `domain/` holds models and **ports** (Protocols). It imports nothing else from the project.
- `application/` holds use cases; it depends only on ports.
- `infrastructure/`, `sources/`, `workers/`, `api/` are adapters.
- `container.py` is the only place that picks concrete implementations.
- Ingestion and processing only share a topic name and a JSON shape.

Today the bus and repositories are **in-memory** (data is lost on restart), and the
processor runs inside the API process.

## JobVision search

The first search flow has a small orchestrator delegate to a JobVision subagent. It pages through read-only `jv_search` results (up to 200 by default), then fetches each full job with `jv_job` in the same MCP session. It accepts a keyword, optional city, and result limit; it does not use an LLM to interpret free-form preferences yet.

Install `uv` so the app can start the JobVision MCP server with `uvx`, then run the app and send a request:

```bash
curl -X POST http://127.0.0.1:8000/agents/search \
  -H 'Content-Type: application/json' \
  -d '{"keyword":"python developer","city":"Tehran","limit":200}'
```

The current JobVision MCP release uses the PolyForm Noncommercial license. Check its [license](https://github.com/sepehr071/jobvision-mcp/blob/main/LICENSE) before redistributing or using it commercially.
