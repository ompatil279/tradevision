# Architecture

The browser calls same-origin /api/health. Next.js rewrites it to FastAPI /health on the internal network. Only the web and API ports bind to host loopback. There is no browser access to stores and no CORS exception. TanStack Query refreshes every 30 seconds.

FastAPI shares SQLAlchemy and Redis pools per worker, closes them on shutdown and executes blocking probes in a synchronous endpoint on the worker thread pool. A vector distance calculation verifies both SQL connectivity and the extension. Redis PING checks the cache independently. A failure returns HTTP 503 with service flags. GET /live checks process liveness only. No readiness results are cached.

PostgreSQL owns persistent state in a named volume. Initialization SQL runs on a fresh volume only. Redis is disposable. The local development database user owns the database. Before deployment, separate migration and runtime roles, use secret management, TLS and authenticated ingress.

## Planned boundaries

Pipeline jobs will store immutable source snapshots and publish normalized, versioned records. Keep event time, available time and ingest time separately in UTC, with exchange timezone and currency metadata. Join features only when available by the forecast cutoff. Redis must never be the only copy of research data.

Training runs separately from request handling. Version datasets, feature definitions, model hashes and evaluation periods together. Agents will consume read-only dated evidence and return traceable assessments. Keep paper portfolios isolated from research and any broker systems. No market credentials or external AI services are needed in stage 1.
