# Architecture

## 1. Style: a modular monolith with hexagonal boundaries

One deployable Python process to start. Inside it, code is split so that every
technology choice (database, broker, search engine, LLM) sits behind a small
interface (a *port*) and can be swapped without touching business logic.

```
            ┌────────────────────────── job_hunter (one process) ──────────────────────────┐
 HTTP ────► │ api/  (FastAPI)                                                             │
            │   │ uses                                                                    │
            │   ▼                                                                         │
            │ application/   CrawlService · JobProcessor · schedule_sources · registry    │
            │   │ depends on (only interfaces)                                            │
            │   ▼                                                                         │
            │ domain/        models (Job, RawJob, CrawlRun…) + ports (Protocols)          │
            │   ▲ implemented by                                                          │
            │   │                                                                         │
            │ infrastructure/  in-memory bus/repos · APScheduler adapter                  │
            │ sources/         crawler plugins (mock, later: real sites)                  │
            │ workers/         background consumer loops                                  │
            └─────────────────────────────────────────────────────────────────────────────┘
```

**Dependency rule:** arrows point inward. `domain` imports nothing from the
project. `application` imports only `domain`. `infrastructure`, `sources`,
`workers` and `api` import `application`/`domain`. Only `container.py`
(the composition root) knows which concrete class implements which port.

## 2. Components and responsibilities

| Component | Responsibility | Knows about |
|---|---|---|
| `JobSource` (port) + plugins in `sources/` | Fetch postings from one site/API, handle its pagination, rate limits and transient errors. Yield `RawJob`s. | Nothing but its own config and `RawJob` |
| `SourceRegistry` | Maps a plugin type name (`"mock"`) to a factory. Plugins self-register with a decorator; `sources/` is auto-imported. | Factories only |
| `Scheduler` (port) | "Call this async function every N seconds, never overlapping itself." | Callables only. Not crawlers. |
| `schedule_sources` | Glue: for each enabled `SourceConfig`, ask the scheduler to call `CrawlService.run_source`. | Both sides, via interfaces |
| `CrawlService` | One crawl run: create source, iterate `fetch()`, publish each `RawJob`, record a `CrawlRun` (status, duration, error). **Ingestion only.** | Ports |
| `MessagePublisher` / `MessageConsumer` (ports) | The seam between ingestion and processing. Payloads are plain JSON-able dicts. | Nothing |
| `JobProcessor` | The processing pipeline for one `RawJob`: normalize → validate → dedupe → persist → (later) index, embed, match. | `JobRepository` |
| `JobRepository` (port) | Persist and read normalized `Job`s. | `Job` |
| `CrawlRunRepository` (port) | Persist and read execution history. | `CrawlRun` |
| `workers/processor.py` | Loop: consume raw-job messages, call `JobProcessor`. | Ports |
| `api/` | Thin HTTP adapter. No business logic. | `Container` |

## 3. Main data flow

```mermaid
sequenceDiagram
    participant S as Scheduler
    participant C as CrawlService
    participant P as JobSource plugin
    participant B as Message bus
    participant W as Processor worker
    participant R as JobRepository
    participant A as API

    S->>C: run_source(config) every N s (no overlap)
    C->>P: fetch()
    loop each page / posting
        P-->>C: RawJob
        C->>B: publish("jobs.raw", RawJob)
    end
    C->>C: save CrawlRun (status, duration, error)
    B-->>W: RawJob message
    W->>R: JobProcessor.process → upsert(Job)
    A->>R: GET /jobs
```

Ingestion and processing share **only** the topic name and the JSON shape of
`RawJob`. A crawler failing, or a slow processor, cannot break the other side.

## 4. How components communicate

- **Synchronous calls through ports** for request/response things (API → repositories).
- **Messages through `MessagePublisher`/`MessageConsumer`** for the one place where decoupling pays off: crawl → process. Later, matching/indexing/embedding can subscribe to a `jobs.stored` topic the same way.
- **Dependency injection by constructor.** No DI framework. `container.py` wires everything by hand; tests build their own wiring.
- **Plugins** are discovered by importing everything in `job_hunter.sources`; each module registers itself. Core code never names a concrete crawler.

Delivery semantics to design for from day one: messages may be **delivered more
than once** (every real broker does this). So `JobProcessor` must be
**idempotent** (upsert keyed by `source + external_id`). That single rule is
what makes swapping the in-memory bus for Kafka/Redis/Postgres safe later.

## 5. Technology evaluation

| Technology | Needed in v1? | What it solves | Cost | Simpler alternative | How to add later |
|---|---|---|---|---|---|
| **Kafka** | **No** | Durable, replayable, multi-consumer streams at high volume | JVM broker (~1 GB RAM+), operational learning curve; you'd have maybe thousands of messages/day | In-process `asyncio.Queue` now; then a Postgres-backed queue (`SELECT … FOR UPDATE SKIP LOCKED`) or Redis Streams if you need a separate worker process | Implement `MessagePublisher`/`MessageConsumer`; keep processor idempotent; run `workers/` as its own process |
| **PostgreSQL** | **Yes, soon** (first real infra step) | Relational storage, JSONB for raw payloads, full-text search, `pgvector`, and a job queue — in one service | One container, modest RAM | SQLite (+FTS5, sqlite-vec) if you want zero ops | Implement `JobRepository` / `CrawlRunRepository` |
| **Elasticsearch** | **No** | Rich full-text relevance, facets at scale | JVM, 1–2 GB+ heap, cluster tuning | Postgres `tsvector` + GIN index handles 100k+ postings easily | Implement a `JobSearchService` port when `JobRepository` filtering stops being enough |
| **Vector DB** (Qdrant, Milvus…) | **No** | ANN search over millions of vectors | Another service to run/back up/sync | `pgvector`: brute-force or HNSW over <1M vectors is fine on CPU | Behind an `EmbeddingProvider` + `JobSearchService`; embeddings table next to jobs |
| **NoSQL** (Mongo…) | **No** | Schema-less storage | Another database, weaker queries | The point of normalization is a common schema; keep `raw_payload` as JSONB | n/a |
| **Semantic search** | **Later** | Match across different terminology | CPU embedding of a few thousand jobs is minutes, not hours | Keyword + skill filters first | `EmbeddingProvider` port; local models such as `bge-small` / `all-MiniLM-L6-v2` (sentence-transformers) or Ollama `nomic-embed-text` |
| **Ollama** | **Later** | Local LLM: explanations, suitability analysis | CPU inference of 3B–8B quantized models is a few tokens/s | Rule-based explanations ("matched skills: …") | An `LLMClient` port, only when the first LLM feature is written. Run it on **shortlisted** jobs, in a background task, never in the ingestion path |
| **RAG** | **Later** | Feeding the *relevant* CV chunks + job text into a small-context CPU model | Chunking + retrieval code; no extra infra if pgvector exists | Pass the whole CV (fails on small context windows) | It is just "embed CV chunks → retrieve top-k → build prompt"; reuses `EmbeddingProvider` |
| **APScheduler 3.x** | **Yes** | Interval jobs, `max_instances=1` (no overlap), coalescing missed runs | One small library | A hand-rolled `asyncio` loop (30 lines, great learning exercise) | Already behind the `Scheduler` port |

## 6. Ports: what exists now and what is deliberately deferred

Exist now (each has a concrete, used implementation):

- `JobSource`, `MessagePublisher`, `MessageConsumer`, `Scheduler`, `JobRepository`, `CrawlRunRepository`.

**Not** a port, on purpose:

- `JobProcessor` is a concrete application service: a pipeline of steps. There is one way to process a job; an interface with a single implementation adds nothing. Individual steps (dedupe, enrichment) can become pluggable if you need that.

Deferred until the feature is written (signatures sketched so you know where they fit):

```python
class JobSearchService(Protocol):        # when full-text/semantic search arrives
    async def search(self, query: str, filters: JobFilters, limit: int) -> list[Job]: ...

class JobMatcher(Protocol):              # "JobMatchingService": first impl is plain filters
    def score(self, job: Job, prefs: JobPreferences) -> MatchResult: ...

class EmbeddingProvider(Protocol):       # local-only by default (privacy)
    async def embed(self, texts: list[str]) -> list[list[float]]: ...
```

Add them in the commit that writes their first real implementation.

## 7. Key decisions and reasoning

1. **Hexagonal over layered-with-ORM-everywhere.** You said you want to replace the DB or retrieval without rewriting core logic. Ports make that a one-file change.
2. **Message seam kept even though v1 is in-process.** It costs ~40 lines and forces the ingestion/processing separation you asked for. The broker can change later without touching either side.
3. **Pydantic models in the domain.** A purist would use dataclasses, but you will serialize to JSON for the API, the bus and (later) JSONB. Pragmatic trade-off: the domain depends on Pydantic.
4. **Crawlers are async generators** (`fetch() -> AsyncIterator[RawJob]`). Pagination is just a loop, memory stays flat, and a failure mid-way still leaves earlier postings published.
5. **Scheduler knows nothing about crawlers.** It schedules opaque async callables; `schedule_sources` is the only glue.
6. **Overlap prevention is in the scheduler adapter** (`max_instances=1`). That is correct for one process. With multiple processes you'd need a DB lock/lease; flagged as a later concern.
7. **Plugin discovery by auto-import**, not entry points. Simplest thing that satisfies "add a file, don't edit core". Entry points can be added later for out-of-tree plugins.
8. **Source config in a TOML file** (`config.toml`), managed through `SourceConfig`. Later the API can persist configs in the DB; the model does not change.
9. **Privacy by default:** nothing in the design sends data out. Resume features will only get local `EmbeddingProvider`/LLM adapters; no cloud adapter exists.

## 8. Project structure

```
job hunter/
├── pyproject.toml            # deps, tooling
├── config.example.toml       # copy to config.toml
├── README.md
├── docs/ARCHITECTURE.md
├── src/job_hunter/
│   ├── main.py               # entry point (uvicorn)
│   ├── config.py             # Settings (env + TOML)
│   ├── logging_config.py
│   ├── container.py          # composition root (the only place that wires concretes)
│   ├── domain/
│   │   ├── models.py         # Job, RawJob, SourceConfig, CrawlRun, JobPreferences
│   │   └── ports.py          # Protocols: JobSource, repositories, bus, Scheduler
│   ├── application/
│   │   ├── registry.py       # SourceRegistry + @register_source + discovery
│   │   ├── crawl_service.py  # one crawl run (ingestion)
│   │   ├── scheduling.py     # SourceConfig -> Scheduler glue
│   │   └── processing.py     # JobProcessor (pipeline skeleton)
│   ├── infrastructure/
│   │   ├── memory.py         # in-memory bus + repositories (v1 stand-ins)
│   │   └── scheduler.py      # APScheduler adapter
│   ├── sources/              # crawler plugins; every module here is auto-imported
│   │   └── mock_source.py
│   ├── workers/
│   │   └── processor.py      # consumer loop for the processing pipeline
│   └── api/
│       ├── app.py            # create_app + lifespan (starts scheduler & worker)
│       └── routes.py
└── tests/
```

It is flat on purpose: one level of packages, one module per concern. Split a
module into a package only when it gets uncomfortable to read.

## 9. Decisions I am handing back to you

These are real design choices that I did **not** make silently:

1. **Where does normalization live?** A central `normalize(raw)` (what the skeleton stubs) vs. each plugin providing `normalize(raw) -> Job`. Central is easier to keep consistent; per-plugin keeps site quirks out of core. Think about which hurts less when you add the third site.
2. **First real database:** PostgreSQL (my recommendation; one service covers storage, FTS, vectors, queue) or SQLite for zero-ops start.
3. **Retries:** per-request retry/backoff inside each plugin (shared helper) vs. whole-run retry in `CrawlService`. Probably both, at different levels. Decide the responsibility split.
4. **User state** (saved/applied/dismissed/reviewed): a separate `JobState` record keyed by job id, not fields on `Job`. A posting is external data; your decision about it is yours. Not in the skeleton.
