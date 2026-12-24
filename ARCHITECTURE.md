# Architecture

The browser calls same-origin /api/health. Next.js rewrites it to FastAPI /health on the internal network. Only the web and API ports bind to host loopback. There is no browser access to stores and no CORS exception. TanStack Query refreshes every 30 seconds.

FastAPI shares SQLAlchemy and Redis pools per worker, closes them on shutdown and executes blocking probes in a synchronous endpoint on the worker thread pool. A vector distance calculation verifies both SQL connectivity and the extension. Redis PING checks the cache independently. A failure returns HTTP 503 with service flags. GET /live checks process liveness only. No readiness results are cached.

PostgreSQL owns persistent state in a named volume. Initialization SQL runs on a fresh volume only. Redis is disposable. The local development database user owns the database. Before deployment, separate migration and runtime roles, use secret management, TLS and authenticated ingress.

## Planned boundaries

Pipeline jobs will store immutable source snapshots and publish normalized, versioned records. Keep event time, available time and ingest time separately in UTC, with exchange timezone and currency metadata. Join features only when available by the forecast cutoff. Redis must never be the only copy of research data.

Training runs separately from request handling. Version datasets, feature definitions, model hashes and evaluation periods together. Agents will consume read-only dated evidence and return traceable assessments. Keep paper portfolios isolated from research and any broker systems. No market credentials or external AI services are needed in stage 1.

## Stage 2 web client

The Next.js App Router serves the dashboard at / and statically generates 17 named sections from frontend/lib/routes.ts. The shared workspace owns navigation, keyboard search, theme and instrument selection. TanStack Query loads the snapshot through frontend/lib/mock-data.ts. Replace loadSnapshot and the candle generator with validated, versioned responses when the data API is ready. Demo intervals are illustrative and do not enforce exchange hours.

Price charts and institutional comparisons load on demand. Watchlists and alert thresholds use browser storage. Paper fills are transient. The assistant matches a small set of keywords. These interactions are independent of the real readiness probe in Settings. The five-minute query freshness window refers to snapshot retrieval, not the sample market date.

## Stages 3–5

The versioned FastAPI service provides read-only research collections and a separate owner-scoped workspace. Authentication uses revocable sessions. Alembic owns the database schema. Redis caches only shared lists, throttles authentication and carries post-commit notifications. The [API guide](docs/API.md) describes the trust boundaries.

Explicit importer commands load licensed bars or public dated references. PostgreSQL stores time-aware revisions and original raw prices. Technical analysis consumes cutoff-filtered bars from exactly one source. The [stored-data workspace](http://127.0.0.1:3000/data) uses these APIs and has no synthetic fallback. Simulated imports must be marked simulated. The dashboard and original research examples remain independent.

## Stage 6 · Global and macro intelligence

Explicit CLI imports in backend/global_data.py validate native units and write immutable observation versions under a transaction lock. Alembic revision e46f86dc82e6 adds global_observations. FastAPI reads eligible vintages and existing Stage 4 records in backend/global_api.py. The report path performs no upstream HTTP requests. backend/global_engine.py replays information at Indian cutoffs and computes descriptive statistics and a rules-based brief. backend/global_demo.py is isolated from ingestion.

The Global Markets client separates query caches by mode, report date, series and window. Stored mode has no simulated fallback. This local version loads eligible histories into memory per request. Before scaling, partition by series and time, precompute cutoff snapshots and invalidate them on new vintages. See [timing and calculation rules](docs/GLOBAL.md).

## Stage 7 · Financial news

An optional Compose worker runs backend.news independently of web traffic. backend.news_sources fetches a closed endpoint list, bounds responses and parses feed metadata. backend.news_nlp verifies pinned CPU model files and computes classification, extractive summaries and entity tags. No feed data is interpreted as an instruction. Each feed commits article and sentiment records together under an advisory lock. Failures are isolated per source.

Migration 94202a883dab adds a unique article fingerprint, retained excerpt, cluster ID and JSONB evidence. Index-only records may lack a publication timestamp. The API checks availability and ingestion cutoffs before computing trends or exposing conflicts. The dashboard and News page share a local query cache. They never substitute simulated stories for unavailable data. See [news methodology](docs/NEWS.md) for window limits and trust assumptions.

## Stage 8 · Geopolitical intelligence

The geo profile enables separate news and geopolitical polling workers. The latter scans dated news and two official public sources. An advisory lock serializes evidence writes. PostgreSQL stores event times and provenance in geopolitical_events. geo_signals stores immutable episode metadata, an optional news link and a 384-dimensional vector. A local ONNX encoder is shared with the news infrastructure using separate model files.

FastAPI performs exact pgvector cosine retrieval, then applies structured similarity, evidence and time checks. backend/geo_study.py selects independent per-asset windows, keeps realised results separate from the historical sample and reports benchmark availability. The frontend requests the overview and a single selected study, with cutoff-specific query keys. The detailed [runbook](docs/GEOPOLITICS.md) documents selection biases and missing data.

## Stage 9 · Precious metals

The metal_data CLI stores timestamped scalar vintages by provider, basis, contract and expiry. Shared macro readings remain in global_observations. The metal_engine cursor advances by historical availability and supplies separate gold and silver feature builders. The API joins stored news and event evidence, serves descriptive charts and exports realised spot outcomes. Futures never roll automatically. Read [METALS.md](docs/METALS.md) for source conventions and calculation boundaries.

## Stage 10 · Equity research

The disclosure importer reuses exchange and asset IDs so authenticated watchlists and stored technical analysis address the same listing. Alembic adds equity_disclosures for complete statement vintages, textual updates and source provenance. The existing scalar fundamental_data API stays available. Equity queries filter observation, publication and availability before comparing periods, quotes or peers. Issuer disclosures are independent of the demonstration snapshot. See [EQUITIES.md](docs/EQUITIES.md).

## Stage 11 · Offline model worker

An opt-in trainer container reads the same PostgreSQL records as the API. Point-in-time adapters reuse global replay, news aggregation, geopolitical risk, company statements and commodity features. The worker writes one immutable JSONB report per experiment to model_versions. FastAPI reads these reports and applies the freshness rule. Next.js displays them separately from demonstrations. Web requests cannot start training or deserialize model binaries. See [experiment design](docs/PREDICTIONS.md).

## Stage 12 · Model validation

The offline replay worker reuses Stage 11 estimators with an outer assessment boundary. Each immutable tv12 snapshot stores fold provenance, pre-outcome features by digest, model estimates, realized outcomes, optional execution records and fixed ensemble gates. FastAPI computes interactive strategy comparisons over saved rows. PostgreSQL triggers protect both legacy predictions and the version registry. Issued tv11 reports use a separate cursor-paginated endpoint. See [the evaluation protocol](docs/BACKTESTING.md).

## Step 13 · Decision research

The trainer computes development-fold evidence profiles and a current-origin prediction from the frozen final fold. Only successful tv12 validation stores that prediction. Existing immutable versions remain unchanged. FastAPI reads the selected snapshot, rechecks market freshness and local schedules, then packages eight specialist findings, model evidence, historical comparisons, risk checks and a decision. The Next.js route has no write path to orders or accounts. See [the decision protocol](docs/DECISIONS.md).

## Step 14 · TradeVision Copilot

The browser sends one question and bounded context to FastAPI. The local planner validates tool names, instruments, event identifiers, shocks and horizons. A fixed dispatcher retrieves structured records through the existing research services and SQLAlchemy. Geopolitical comparisons reuse the pgvector event study. The server builds claims, chart series and references from retrieved values. Optional inference can rank evidence types by index only. No generated code, SQL, prose or numbers enter the answer.

Portfolio retrieval resolves the bearer session on each call and filters the ledger by owner. No inference service participates in this path. Scenario fits run in memory and never write predictions. See [Copilot](docs/COPILOT.md).

## Step 15 · Paper accounts

The private API and the Compose paper worker share one PostgreSQL row per owner. A row lock serializes commands and bar processing. The JSONB document keeps ordered tickets, cash, marks, positions, journal, settings, reports and delivery status together. The database disallows rewriting final orders and deleting books. Before saving, reconciliation compares settled ledger quantities, cash, basis, fees, slippage and P&L with the projected state. This local design reads the full history on writes. Partition the ledger and paginate history before high-volume use.

The worker checks release and ingestion times, reads NSE bars, queues eligible Step 13 setups and builds IST reports. Fills commit separately from optional research and notification work. Only the worker has outbound credentials. Delivery is claimed before I/O so a crash may lose a notice. No broker order API is present. The [paper protocol](docs/PAPER.md) covers order priority, limitations and calendar configuration.
