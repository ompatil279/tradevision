# Development log

## 2026-12-22 · Stage 1

Started from an empty GitHub repository. Added the architecture and research plan, API probes, frontend status view, container definitions and CI in separate commits.

Local verification used native processes because this workspace lacked a Docker daemon. PostgreSQL 16 with pgvector and Redis ran on loopback. The production Next.js build served the homepage and forwarded /api/health to FastAPI. The smoke script checked the homepage, direct API and proxied response.

Four readiness tests passed, including separate and combined failures. Ruff, TypeScript and ESLint checks passed. Chromium displayed healthy status at 390 px and 1280 px without horizontal overflow. Stopping Redis and refreshing produced HTTP 503 with only Redis offline. Research imports included scikit-learn, XGBoost and LightGBM.

The [GitHub Actions workflow](https://github.com/ompatil279/tradevision/actions/workflows/ci.yml) verifies a clean install, Compose build, container startup and smoke test on Ubuntu.

## 2026-12-22 · Stage 2

Replaced the service overview with an 18-page market workspace. Retained live service health in Settings. Added an isolated synthetic snapshot, dynamic chart imports, crosshair OHLC and volume, screener links, a local watchlist, demo research tools and explicit data-state previews.

Inspected dark and light layouts in Chromium. Removed horizontal overflow during the desktop-to-mobile transition, kept chart controls independent of form submission and synchronized sparklines with daily candles. TypeScript, ESLint and the production build passed. The browser script covers 18 routes at five widths and representative interactions. A separate smoke run reached the API and both stores through Next.js, and Settings showed all three services online.

The frontend has no live financial data, forecasting service, notification delivery or execution capability. Backtesting is a synthetic buy-and-hold example. Simulated orders reset on leaving the page.

## 2026-12-22 · Stage 3

Added PostgreSQL records for all requested domains and revocable sessions. Tested blank upgrade, downgrade and upgrade, schema drift, Redis caching, scoped access, password verification, paper balances and authenticated WebSocket events. Seven tests passed on disposable PostgreSQL and Redis. Corrected Redis expiry compatibility. Chromium registered a generated test account through Next, persisted a portfolio and signed out. Production build, type checks, lint and smoke checks passed.

## 2026-12-22 · Stage 4

Tested 2–3 January 2025 reference imports on disposable storage. Two USD/INR and eight Treasury records matched the source observations. Repeating both imported zero rows. A separate 280-bar explicitly simulated CSV loaded in Chromium, with daily and monthly reads. Nine tests passed. The Kite adapter has no configured entitlement in this environment. No market data, passwords or provider tokens are checked in.

## 2026-12-22 · Stage 5

Added on-demand technical analysis with NumPy and TA-Lib. Independent checks covered SMA, EMA, RSI, Bollinger, ATR, ROC, VWAP and historical volatility. Tested warm-up, missing volume, causal prefixes, action-free historical revisions and breakout flags. Chromium selected indicators on an isolated 280-bar simulated series, drew and cleared levels and lines, switched timeframes, changed the as-of cutoff and checked desktop and mobile widths. No production predictions or orders were generated.

## 2026-12-23 · Step 6

Implemented global and macro imports, revision history, an India pre-market API, five correlation horizons and seven signed lags, regime screens, a map and downloadable reports. Added [run instructions and interpretation limits](docs/GLOBAL.md).

- Imported 91 records across 16 series for 1–10 January 2025 from seven public connectors in a disposable database. No vendor data was committed. FRED pagination and vintage timing used fixtures. Licensed coverage remains open.
- Verified upgrade, downgrade, re-upgrade and schema comparison on PostgreSQL with pgvector and Redis. All 27 tests passed. The suite caught a NumPy boolean serialization issue during development. Explicit conversion fixed it.
- Checked the production frontend with Chromium across 18 routes and five widths. Verified mode isolation, map focus, heatmap selection, report date and text download. Reviewed the rendered global page on desktop and mobile.

## 2026-12-23 · Step 7

- Added local ONNX FinBERT inference, an optional scheduled worker, nine source adapters, article evidence, event analysis, first-seen replay, source links and a responsive News page. Removed synthetic headlines from the homepage and news route.
- Retrieved 113 RSS items from the RBI, Federal Reserve, ECB, SEC, BSE, Microsoft and NVIDIA into disposable storage. Replaying the same inputs added zero duplicates. GDELT returned HTTP 503 on repeated attempts. Finnhub had no supplied credential. Exercised both response formats with fixtures.
- Reviewed rendered articles, corrected misclassification of ETF names and excluded numeric table fragments from sentence selection. Checked extract containment against retained source text. No publisher content or downloaded weights were committed.
- Verified Alembic upgrade, downgrade, re-upgrade and schema consistency. All 37 tests passed with PostgreSQL, Redis and real CPU model checks enabled. Frontend lint, types, production build and Chromium checks across 18 routes and five widths passed.

## 2026-12-23 · Step 8

Added the geopolitical collector, historical archive loader, date-aware risk dashboard, GIS markers, MiniLM embeddings, pgvector comparison, structured explanations and benchmarked event studies. Migration 67af34ed580c links evidence versions to the existing event and news tables.

- A disposable live run ingested 21 USGS records and 49 Federal Register records across the two searches. Repeat earthquake ingestion inserted zero duplicates. The first index saturated under concentrated trade coverage. Added diminishing category contributions and a regression check. Corrected stretched mobile markers and incomplete evidence extracts.
- All 49 tests passed locally with PostgreSQL, pgvector, Redis, MiniLM and FinBERT. Verified upgrade, downgrade, re-upgrade and schema comparison. Checked production build, browser interactions and 18 routes at five widths with both populated and empty storage.
- Verified the calculations with controlled price fixtures. Public notices alone did not provide a price panel or enough evidence for market direction. No market data, retrieved notices or weights were committed.
- GitHub integration exposed a missing extension on standalone PostgreSQL. The Stage 8 migration now enables vector before creating the embedding column. Repeated all 49 checks on a clean database without the Compose initialization script.

## 2026-12-23 · Stage 9

Replaced the metals demo with a stored-data dashboard. Added independent gold and silver pipelines, imports, versioned observations, India comparisons and five historical label horizons. The public import populated 3,262 metal and driver records and 498 shared observations in disposable PostgreSQL. All nine sources responded, including 1,606 World Bank monthly price observations. MCX and domestic retail coverage still require authorised imports. No forecasts were generated.

Verified Alembic upgrade, downgrade, re-upgrade and schema checks with PostgreSQL 16, pgvector and Redis. The test run passed 54 cases with two optional model checks skipped. Ruff, TypeScript, ESLint and the production build passed. Chromium covered 18 routes at five widths with both populated and empty databases. Checked price selectors, heatmap history and the 63-session silver export. Local tests used native processes. GitHub Actions covers Compose.
