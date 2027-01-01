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

## 2026-12-23 · Review of Stages 1–9

Reviewed the implementation at faa72c9 and tested the fixes in aa803d8. No Stage 10 work was started.

| Stages | Checks and findings |
|---|---|
| 1–3 | Ran native production Next.js, FastAPI, PostgreSQL 16 with pgvector and Redis. Smoke checks passed through both API paths. Stopping Redis changed readiness from 200 to 503 while PostgreSQL stayed healthy. Alembic upgrade, downgrade to base, re-upgrade and schema comparison passed on disposable storage. Checked user isolation, session handling, simulated balances, cache and WebSockets. |
| 4–5 | Aligned decimal validation with database precision. Corrected the IST date picker so today uses the latest available data and earlier dates constrain both charts and reference readings. Rolling VWAP and volume SMA now recover after 20 complete bars following missing volume. Cumulative OBV remains unavailable. |
| 6 | Reproduced a missing weekday counted as a single NIFTY return. Kept missing sessions on the lag axis, excluded affected returns and suppressed the 20-session regime across gaps. Tested holiday overrides and independent correlation and volatility formulas. |
| 7 | RBI, Fed and ECB yielded 45 items. A second pass inserted zero duplicates. BSE, SEC, Microsoft and Nvidia parsed separately. GDELT returned 503 twice. No entitlement checks for Finnhub. |
| 8 | Local MiniLM and pgvector checks passed. The public run added four news events, 20 USGS records and 52 Federal Register records. Event research excludes futures from spot comparisons. Similarity and return tests do not validate causal effects. |
| 9 | All nine public imports responded. Compared 803 monthly observations per metal against stored values and independently recomputed monthly annualised volatility, the latest monthly ratio and both INR conversions. All ten metal/horizon exports remained empty with only averages and snapshots. Tested actual label logic on fixtures. Shared exact spot data with Stages 6 and 8 and read eligible Stage 4 FX and yield inputs. |

The final local suite passed 62 tests without skips, including CPU FinBERT and MiniLM. Two upstream test framework deprecation warnings remain. Ruff, TypeScript, ESLint, production build and browser checks passed. Chromium exercised the 18 main routes and the separate stored-data view at 320, 390, 768, 1080 and 1440 pixels. The additional chart test used disposable fixtures. Repeated the main route checks against public imports.

The UI still contains labelled demo instruments, forecasts, performance, sample trading and assistant responses. The global scenario is explicitly selected and separate from stored mode. Clarified the homepage outlook and stored risk labels. The review verifies selected calculations and data flow, not independent vendor accuracy or market-wide completeness. Broker and licensed archives, full holiday calendars and representative model calibration remain open. No trading or forecast model was enabled.

## 2026-12-23 · Stage 10

Added Alembic revision 78b083315ba0 and an atomic, idempotent disclosure importer. The initial archive contains 16 sourced records for three Indian listings. Inputs are manually normalized, with date-only releases deferred until the following midnight IST. The Infosys ownership filing uses a retrieval bound. Stored prices, company news and estimates must be available by the selected cutoff.

Built the equity screening and issuer APIs, nine rule groups and nine screens. Added historical company pages, financial charts, peer comparisons, disclosure links, watchlist saving and navigation to stored technical analysis. Fixed swapped exchange and symbol labels during testing, restored the demo sector shortcut and corrected technical navigation to retain the selected company.

Local verification used PostgreSQL 16, pgvector, Redis, FastAPI and the production Next.js build. Migration upgrade, downgrade, re-upgrade and schema checks passed. All 68 Python tests passed with two framework deprecation warnings. Ruff, TypeScript, ESLint, build and smoke checks passed. Chromium exercised 18 routes at five widths and the stored-data regression. The dedicated equity check verified the nine preset options, quarterly screen, ROE filter, historical filing selection, statement controls, private watchlist save and INFY technical lookup.

The archive is a small historical selection. Live exchange-wide ingestion, price entitlements and representative validation of thresholds remain open. Missing source data is not replaced with demo values.

## 2026-12-23 · Stage 11

Added the optional CPU trainer, as-of features, purged validation, calibration, interval and volatility estimators, SHAP, baseline gates, immutable version reports and a read-only prediction dashboard. The previous demo is still selectable. See [the experiment guide](docs/PREDICTIONS.md).

Local verification used native PostgreSQL with pgvector, Redis, FastAPI and production Next.js. Schema upgrade, downgrade and drift checks, Ruff, TypeScript, ESLint, production build, smoke checks and 81 tests passed with two dependency deprecation warnings. Chromium checked 18 routes at five widths. A separate disposable database exercised a populated gold forecast at all five widths. Fixed handling of news without publication times and a browser-native progress bar that miscoloured bearish probabilities.

All fitted-model checks used synthetic fixtures isolated from the project data. The empty gold archive correctly withheld all four horizons. Real-world predictive skill, calibration quality and profitability remain unverified. The trainer image was not built locally because the Docker daemon was unavailable.

Added a Compose CI check for the optional trainer image. It runs all four gold horizons against an empty archive and checks abstention through the frontend proxy.

## 2026-12-23 · Step 12

Added immutable records, offline walk-forward model replay, historical execution files, fixed validation gates and the Backtesting and Prediction History screens. Retained the prior demo controls. Corrected a desktop form layout issue found during visual inspection.

Local verification passed 88 tests including the two optional NLP checks. PostgreSQL upgrade, downgrade and schema checks, Redis, API and proxy smoke tests, TypeScript, lint and production build passed. Chromium checked all 18 routes at five widths. A populated disposable replay checked charts and changing model, capital and evaluation period. Two dependency deprecation warnings remained.

Expanding and rolling runs used an isolated synthetic silver fixture. It failed the validation gates and remained experimental. No real instrument or market regime performance is claimed. Refer to docs/BACKTESTING.md for input requirements and assumptions.

## 2026-12-24 · Step 13

Added AI Decisions and a read-only endpoint for twelve research roles. Bound eligibility to the final replay fit, preserved the earlier registry and added development-only feature selection with separate sign confirmation. Added vetoes for expired or replaced prices, opposing evidence, limited comparables and event risk. The dashboard shows failed gates, rejected inputs and eligible paper levels.

Local checks passed 98 tests including the two optional NLP checks, with two dependency deprecation warnings. Verified schema migration and drift checks, Redis, API proxy, production build, TypeScript, lint and formatting. Chromium checked 19 routes at five widths. A disposable fixture exercised a populated setup and the evidence filters. No synthetic forecast was published. No real-market model or Step 13 strategy performance is claimed.

## 2026-12-24 · Step 14

Added TradeVision Copilot, read-only service calls, dated references, a private paper concentration check and a hypothetical simulator. Kept the old assistant on the Demo tab. Optional cloud and Ollama clients select an evidence category with server validation.

Local suite passed 119 tests with two dependency warnings. Checked PostgreSQL migrations, Redis, proxy connectivity, lint, types and the production build. Chromium covered 19 routes at five widths. A separate populated scenario check exposed a UTC weekday issue in the fixture. Anchoring it to the Indian close yielded 28 five-session windows. Verified the chart, price-history follow-up and portfolio sign-in prompt at the browser. No test prices were published. Provider checks used mock responses. No real-market profitability or forecast quality was evaluated.

## 2026-12-24 · Step 15

Added the paper ledger, transaction safeguards and owner-only API. Connected the Portfolio, Paper Trading and Alerts pages, retained the original Demo views and added virtual holdings to Copilot. Added the IST paper worker and documented qualifying feeds, stop priority, external notification consent and the limits of paper execution.

Tested a PostgreSQL upgrade, downgrade, re-upgrade and schema drift check. The local suite passed 147 tests with two dependency deprecation warnings, including FinBERT and MiniLM. A test exposed an auto-size placeholder being checked against volume before sizing. Moved participation checks after risk sizing. Verified first-availability timing, idempotent processing, finalized-order protection, account separation, risk limits, worker reports and mocked SMTP and Telegram sends. Frontend checks, production build, proxy, PostgreSQL/pgvector and Redis smoke checks passed. Exercised 19 routes and the signed-in paper workflow at five widths in Chromium.

No external alerts, live broker orders or market performance claims. Real execution quality, unusual sessions and delivery to user-configured endpoints remain unverified.

## 2027-01-01 · Compare markets and dashboard breadth

Added /compare and dashboard navigation. The page matches daily dates before computing returns. Local inputs stay in the browser. Default examples and dashboard breadth use synthetic data. See [Explorer](docs/EXPLORER.md) for calculation details and limitations.

Passed 49 frontend tests, TypeScript, ESLint, production build and Ruff on the browser script. Ran Chromium against Next.js and FastAPI with disposable PostgreSQL and Redis. Checked the 19 sidebar routes and comparison workspace across five widths, benchmark swapping, keyboard inspection, local imports and export contents. Fixed the light theme upload contrast and disambiguated chart controls in the test. No live prices or prediction validation were involved.
