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

## Stored technical analysis

GET /api/v1/market/technical accepts the same arguments as /api/v1/market/series. Example query for an imported asset is ?asset_id=1&source=licensed-eod&timeframe=1d&basis=raw&limit=500. Use the actual asset and source from /market/coverage. The response includes OHLC bars, per-bar indicator arrays, latest values, indicator notes, pattern flags and comparison counts. Null values indicate warm-up or missing inputs. Technical values are computed on demand. The technical_indicators table is reserved for later materialized runs.

The server selects the latest available revision for each timestamp at the requested cutoff before computing any feature. It excludes the current calendar week or month when aggregating. Missing input sessions can make historical aggregates partial. Inspect gap counts. Intraday bars must be supplied at the requested interval and labelled at close. All calculations use the returned window. Changing its length affects initialisation, cumulative values and the first intraday VWAP session. Prices can be adjusted from supplied factors. Volumes remain as reported.

The directional score adds at most one vote per family. Trend compares 20 and 50 SMA, momentum uses RSI 14 outside 45–55, and volume compares OBV with ten bars earlier. A missing vote is omitted. Volatility, other correlated indicators and chart patterns do not contribute additional votes. The result ranges from −3 to +3 and is unavailable before 50 bars. It has no calibrated predictive interpretation. Scores can appear on stale or incomplete series, so check the source and timestamps first.

High and low pivots require two completed bars on each side. Trendlines start only once a second pivot is confirmed. Double tops and bottoms require at least four bars of separation and 1.5% price tolerance. Shoulder candidates use 2% tolerance and head separation, without neckline confirmation. Other flags use 20-bar boundaries, 20/50 crosses, RSI divergence at pivots, four candle patterns, a two-times prior volume average, full range gaps and a 4% consolidation range. These are heuristic labels. The chart supports manual levels and two-point lines. Drawings are local to the chart and clear on a new series.

## News intelligence

GET /api/v1/news/intelligence returns stories, trend points, companies, instruments, sectors, commodities, topics, event count and the snapshot time. Supply an optional timezone-aware as_of cutoff, for example `?as_of=2026-12-22T10:00:00Z`. Future cutoffs return 422. Up to 500 articles from eight days are included. The graph uses only items already available and ingested by each point. Missing scores are null. The raw collections are /api/v1/news-articles and /api/v1/sentiment-scores. Index-only records retain observed_at and nullable published_at. See [News](NEWS.md) for import and scoring details.

## Geopolitical intelligence

GET /api/v1/geo/overview returns the composite index, rolling timeline, country centres, event evidence and escalation IDs. GET /api/v1/geo/events/{event_id} returns a selected event, historical matches, exclusion reasons, explanations and asset matrix. Both accept optional timezone-aware as_of timestamps. Future dates return 422. Events unavailable by the requested time return 404. The existing /api/v1/geopolitical-events collection lists raw event rows. See [study definitions and import controls](GEOPOLITICS.md).

## Precious metals

- GET /api/v1/metals/dashboard returns dated series by basis, INR comparisons, drivers, risk, sentiment, volatility and seasonal changes.
- GET /api/v1/metals/dataset?metal=SILVER&horizon=21 downloads JSON training rows or an empty array with a coverage notice. Valid horizons are 1, 3, 5, 21 and 63 sessions.

Both endpoints accept an optional offset-aware as_of timestamp. See [metals](METALS.md) for the import schema and target definition.

GET /api/v1/metal-observations exposes individual metal vintages with source and timestamp filters. Exact USD spot closes also feed global reports and geopolitical studies. Event studies require availability strictly before their cutoff. The shared market importers can supply Frankfurter USD/INR and Treasury US10Y to the metals dashboard.

## Equity research

- GET /api/v1/equities/screen returns the eligible universe size, match count, page, sectors, supported fields and nine predefined screens. Use q, sector, preset, sort, descending, offset, limit and repeated rule parameters such as `rule=roe:min:15&rule=debt_equity:max:0.5`. Filters are conjunctive. Nulls sort last.
- GET /api/v1/equities/{asset_id} returns the company, filing vintages, comparable listings, assessment checks and stored news. Use the listing id from the screen.

Both accept scope (preferred, consolidated or standalone) and an offset-aware as_of timestamp. See [the import and assessment guide](EQUITIES.md).

## Experimental forecast registry

GET /api/v1/forecasts?asset=NIFTY%2050&horizon=1&limit=5 returns the universe, horizons and up to 25 recent experiment reports, newest first. Unsupported selections return 422. An empty runs array means no recorded experiment. Each run includes asset, horizon, experimental flag, model_version, prediction_timestamp, validation, provider and available freshness metadata. A successful fresh run adds prediction with current and expected prices, percent return, volatility, direction percentages, price interval and signed SHAP factors. Missing prediction means abstention. See [protocol and commands](PREDICTIONS.md). The legacy scalar predictions endpoint is unchanged.

## Step 12

- GET /api/v1/replays lists immutable replay versions and fixed holdout checks.
- POST /api/v1/replays/{run_id} accepts a JSON strategy. Send {} for default development results. Optional fields are model, period (development or holdout), start, end, capital, allocation, threshold, confidence, participation and slippage_bps. The operation is read-only. Invalid ranges and unknown models return 422.
- GET /api/v1/issued-forecasts returns original Stage 11 publications, newest first. Use limit from 1 to 100 and before with the last ID for pagination.

See [backtesting](BACKTESTING.md) for input contracts, metric definitions and limitations.

## Decision research

GET /api/v1/decisions?asset=NIFTY%2050&horizon=1 returns classification, version, as_of, freshness, horizon, regimes, conflicts, known events, twelve structured findings and a nullable setup. Each finding has analysis, direction, quality, uncertainty, supporting, opposing, sources, timestamp, limitations, role and details. Missing evidence returns an explicit abstention. Unsupported selections return 422. See [AI Decisions](DECISIONS.md).

## TradeVision Copilot

GET /api/v1/copilot/options lists assets and hypothetical shock defaults. POST /api/v1/copilot/ask accepts one question of up to 750 characters and optional context or simulation. Pass the previous response's context object for a follow-up. Only portfolio questions require the account bearer token. Responses are private and uncached. See [Copilot](COPILOT.md).

```json
{"question":"NIFTY price history"}
```

```json
{"question":"Simulate","simulation":{"factor":"Crude oil","assets":["NIFTY 50"],"shock":20,"horizon":5}}
```

Read conclusion, evidence, charts, alternatives, risks, as_of, context, tools, engine and scenario. A null cases value indicates withheld estimates. Read reason for the failed gate or check coverage if results is empty.

## Step 15 · INR paper trading

All paper routes require a bearer session. GET /api/v1/paper returns the NSE universe, providers and the current user's book or null. POST /api/v1/paper/open accepts optional capital (default 100000), source and frame (1d or 1m). Omitting source allows a later one-time connect command. Orders never accept a client fill price, owner, timestamp or validation status.

POST /api/v1/paper/command accepts one action per request. Example requests below are independent. Substitute an eligible asset ID from the account response. Use size for a preview and order to submit. The controls action replaces the entire configuration. Send the complete controls object to preserve your current preferences.

```jsonl
{"action":"connect","source":"licensed-eod"}
{"action":"size","asset":1,"kind":"market","side":"buy","qty":1,"stop":90}
{"action":"order","asset":1,"kind":"limit","side":"buy","qty":1,"price":100,"stop":90,"target":115}
{"action":"cancel","id":1}
{"action":"journal","order":1,"text":"Cancelled before the next session."}
{"action":"watch","asset":1,"kind":"Resistance","level":110}
{"action":"remove","id":1}
{"action":"controls","controls":{"suspended":true}}
{"action":"refresh"}
```

See the OpenAPI schema for field ranges and [paper trading guide](PAPER.md) for timing, delivery and risk assumptions. The legacy paper-trades route is a separate manual record system.
