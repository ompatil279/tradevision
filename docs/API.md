# Local service reference

Run the Compose stack and open [OpenAPI](http://127.0.0.1:8000/docs). The browser proxies /api/v1 through Next. Service checks remain at /health and /live. Use loopback only. Provision TLS, restricted database roles, external rate limiting and a secret store before network deployment.

## Identity and accounts

POST /api/v1/auth/register with email and password (12–128 characters). POST the same shape to /api/v1/auth/login. Use the returned access_token as an Authorization Bearer token for /users/me and private resources under /api/v1. POST /auth/logout revokes it. Password hashes use Argon2id. Random opaque tokens expire after 12 hours and only their digests are stored. Login and registration share a per-email throttle. Settings keeps the token in memory. Leaving Settings discards browser access to the token but does not revoke it. Sign out first to revoke.

Watchlists contain one asset per named list entry. Create and delete watchlists, alerts and portfolios. Paper trades are immutable simulated fills in portfolio currency at user-entered prices. A row lock serializes changes to cash and holdings. Audit logs and backtest results are account-scoped read-only resources. A missing or foreign record returns 404. User identifiers always come from the session.

## Reads and events

Published tables are read-only over HTTP. Use GET collection or GET by numeric ID. Collection paths use hyphens, for example /api/v1/historical-prices?asset_id=1&limit=50. Pass offset using next_offset until null. Supported filters include source, q on text fields, timeframe, asset_id, exchange_id, portfolio_id, start, end and as_of. Use ISO 8601 offsets. The as_of cutoff enforces observation, publication and availability. Ingestion records when this instance acquired a row. Public collections may be cached in Redis for 15 seconds. Private rows bypass that cache. Errors contain error.code and error.message with field paths for invalid input.

Connect to ws://127.0.0.1:8000/api/v1/ws and send the bare bearer token as the first text frame within five seconds. After ready, listen for changed and heartbeat events. Change notifications use FastAPI background tasks and per-user Redis Pub/Sub after commit. Delivery is best effort. Refetch REST on reconnect. Use a durable queue for long-running jobs in later stages.

## Migrations and tests

Compose upgrades on API startup. For local commands from the repository root set DATABASE_URL (postgresql+psycopg) and REDIS_URL. Install backend/requirements.txt and tests/requirements.txt. Run alembic -c backend/alembic.ini upgrade head then alembic -c backend/alembic.ini check. To add a revision use alembic -c backend/alembic.ini revision --autogenerate -m description and review it. Run python -m pytest -q for unit tests. For integration tests use only a disposable database and cache and run TV_TEST_DB=1 sh scripts/check_database.sh. Downgrading to base drops application tables.
