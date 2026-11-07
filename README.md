Job Finder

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
