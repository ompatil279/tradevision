# Implementation checklist

## Stage 1 · Architecture

- [x] Inspect the empty repository and initialize the monorepo on main.
- [x] Describe the project and all 16 stages with exit checks.
- [x] Install web, API and CPU research dependencies. Keep research packages separate from the API image.
- [x] Configure Compose, loopback ports, environment template, persistent PostgreSQL and pgvector initialization.
- [x] Connect the Next.js homepage to FastAPI and both stores. Report service failures independently.
- [x] Add logging, error handling, linting, typing, unit tests, smoke checks and GitHub Actions.
- [x] Run the production web build, API and real stores. Verify healthy responses and a Redis outage in Chromium.

## Stage 2 · Frontend

- [x] Build 18 routes with collapsible navigation, mobile drawer, keyboard search and dark/light themes.
- [x] Add six ticker instruments, interactive price and volume charts, watchlists, outlook, sentiment and global markets.
- [x] Link sector heatmap tiles to the screener. Show bullish and bearish examples, news, risk, events, institutional flows and sample performance.
- [x] Separate labelled fixtures in frontend/lib/mock-data.ts. Keep real readiness probes in Settings.
- [x] Implement demo portfolio, simulated fills, buy-and-hold comparison, assistant lookup, prediction history and browser-local alerts.
- [x] Verify all routes at 320, 390, 768, 1080 and 1440 px. Exercise chart controls, keyboard search, saved preferences, filters and data states in Chromium.
- [x] Run frontend checks, production build, browser checks and full-stack smoke test.

## Stage 3 · Backend

- [x] Implement versioned catalog, research and account APIs, filtering, caching and pagination.
- [x] Implement migrations, authentication, pagination and integration tests.
- [x] Preserve separate demo and live modes when replacing fixtures. Keep provenance and freshness visible.

See [ROADMAP.md](ROADMAP.md) for stages 3–16. No real predictions or orders are enabled.

## Stage 4 · Market data

- [x] Implement explicit CSV, broker candle and public rate adapters, revision-aware reads, incremental updates and coverage checks.
- [x] Add the stored data page, provenance, availability cutoffs, gap checks, raw and adjusted views.
- [x] Verify deduplication against Treasury and USD/INR source records, plus simulated CSV imports and browser display.
- [ ] Connect entitled production market feeds, historical constituent files and complete exchange calendars. Verify symbol mappings, coverage and adjustment rights per provider before enabling live use.

## Stage 5 · Technical analysis

- [x] Implement the requested indicator families, pivot trendlines, levels, pattern flags and directional evidence summary.
- [x] Support stored daily, completed weekly/monthly and explicitly imported intraday series. Show gaps, stale values, source, as-of controls, warm-up and missing volume.
- [x] Add interactive study selection, a separate oscillator pane, annotations and timeframe comparisons under /data.
- [x] Check independent calculations, prefix stability, revision cutoffs, browser chart interaction and responsive layouts.

## Stage 6 · Global and macro intelligence

- [x] Add 54 series definitions, seven public imports, a FRED vintage adapter and timestamped CSV ingestion with revision and schedule support.
- [x] Align releases to Indian sessions and verify five windows, signed lags, sparse samples, DST, regime thresholds and delayed target protection.
- [x] Build the interactive world map, heatmap, sentiment, release calendar, market groups, flows and downloadable India brief.
- [x] Exercise import, migration, API, report export and responsive browser checks.
- [ ] Validate authenticated FRED downloads and entitled datasets against vendor timestamps and full exchange calendars. Confirm historical coverage before production use.

## Stage 7 · Financial news intelligence

- [x] Add an opt-in scheduled worker, seven RSS feeds, Finnhub and GDELT adapters, first-seen timestamps, article deduplication and isolated source failures.
- [x] Integrate pinned local FinBERT, six sentiment labels, source-grounded extracts, named entities, asset scores, source weights, impact, breaking reports, event clustering and possible conflict flags.
- [x] Replace sample headlines on the dashboard and News page with stored articles. Provide source links, evidence, topic filters, trend history and company, fund, commodity and sector sentiment.
- [x] Verify migrations, repeat collection, model inference, API cutoffs and browser interactions. Document limits in [NEWS.md](docs/NEWS.md).
- [ ] Confirm live GDELT service access and entitled Finnhub responses. Measure precision, recall and sentiment calibration on a representative, licensed and independently labelled Indian dataset.

## Stage 8 · Geopolitical intelligence

- [x] Monitor dated news, USGS significant earthquakes and Federal Register notices. Validate reviewed historical imports and pre-event expectations.
- [x] Add 15 event classes, evidence-weighted risk with category concentration limits, escalation alerts, a world map, timeline, country filters and source-linked explanations.
- [x] Store MiniLM embeddings in pgvector and rank prior episodes using text and structured features. Separate realised outcomes and exclude overlapping historical windows.
- [x] Validate seven core assets, sector indices, five horizons, benchmark subtraction, sample counts, dispersion, intervals and missing-data handling. See [the implementation guide](docs/GEOPOLITICS.md).
- [ ] Expand geographic and language coverage. Review classifications and sector mappings against human labels. Validate longer historical event archives with licensed prices and complete exchange calendars before interpreting empirical relationships.

## Stage 9 · Gold and silver

- [x] Add versioned imports, separate drivers, period alignment, units and contract validation.
- [x] Build the stored dashboard, seasonality, volatility, domestic comparisons, currency decomposition, news and risk context.
- [x] Export realised outcomes at 1, 3, 5, 21 and 63 sessions with cutoff and missing-session tests. Keep forecasting disabled.
- [x] Test migrations, public imports, browser controls and responsive layouts. Document [coverage and limitations](docs/METALS.md).
- [ ] Obtain entitled MCX, physical, sector demand and timestamped daily spot archives. Validate source calendars, availability and coverage before training.

## Stages 1–9 review · 2026-12-23

- [x] Run migrations in both directions, verify schema and exercise the production web build, API, Redis outage, PostgreSQL and pgvector.
- [x] Run the full backend suite including both pinned models. Verify authentication, private data isolation, cache, WebSocket and timestamp cutoffs.
- [x] Fix price and volume precision checks, missing-session returns, volume window recovery and IST date selection. Add regression coverage.
- [x] Share exact international spot closes with global and event research. Accept stored public FX and US ten-year yields in metals. Keep futures, indicative quotes, monthly averages and demos separate.
- [x] Verify public imports, duplicate handling and stored metal calculations. Exercise 18 routes and /data at five widths.
- [ ] Recheck GDELT after HTTP 503. Complete the open coverage, licensing, calendar and evaluation items above before financial deployment.
- [ ] Retire remaining illustrative dashboard and prediction panels as validated replacements become available.

The audit covers implementation behavior. It does not establish market coverage, investment suitability or forecasting accuracy.

## Stage 10 · Fundamental analysis and stock screening

- [x] Add normalized versioned filings, separate statement scopes, dated ownership, guidance, rating changes and pre-release estimates. Import 16 source-linked records covering Infosys, TCS and ICICI Bank.
- [x] Calculate annual and quarterly growth, returns, leverage, profitability, valuation, cash flow, ownership changes and earnings surprises. Separate operating companies from banks and NBFCs.
- [x] Expose nine transparent assessments, nine preset screens, combined numeric rules, sorting, sector selection and historical cutoffs.
- [x] Connect company pages, statements, charts, peers, stored news, private watchlists and technical analysis. Preserve the demonstration pages and sector shortcuts.
- [x] Verify migrations, revision handling, price and news cutoffs, calculations and browser interactions. See [EQUITIES.md](docs/EQUITIES.md).
- [ ] Expand authorised issuer coverage, pricing and corporate actions, consensus histories, credit releases and institutional holdings. Review accounting comparability and calibrate lender thresholds before production research.

## Stage 11 · Experimental prediction engine

- [x] Build point-in-time input adapters and independent 1, 3, 5 and 21-session experiments.
- [x] Compare five baselines, four tree ensembles and conditional volatility. Tune on purged walk-forward folds, calibrate separately and reserve the final period.
- [x] Record coverage, model versions, uncertainty, holdout errors, importance and SHAP attribution. Withhold stale or unsuccessful forecasts.
- [x] Connect the read-only API and dashboard. Verify database, browser and synthetic regression tests.
- [ ] Acquire complete permissioned histories, audit timestamps, calendars, splits and coverage, then evaluate on actual instruments. Defer LSTM, GRU and Transformer trials pending adequate data and compute.
- [ ] Collect prospective observations before promoting any issued model.

## Stage 12 · Backtesting and model validation

- [x] Replay the Step 11 families with expanding and rolling windows, purges, fixed holdout, calibration and transparent baseline checks.
- [x] Support dated eligibility, fees, taxes, splits, dividends, liquidity, next-open orders and futures rolls through the execution file.
- [x] Protect forecast history and expose strategy controls, performance charts, model comparisons, regime scores, costs and failed directions.
- [x] Verify database migration and immutability, unit calculations, both window modes and browser behaviour.
- [ ] Acquire permissioned prices, point-in-time constituents, dated fee schedules, roll records and market events for actual performance evaluation. No model has been promoted on test data.
- [ ] Keep Step 13 decisions experimental pending independent prospective evidence.

## Stage 13 · Multi-agent research

- [x] Add twelve roles with timestamped evidence, uncertainty, source references and limitations.
- [x] Learn associations on non-overlapping development outcomes, group related signals, enforce frozen-model eligibility and check current prices and upcoming events.
- [x] Provide seven classifications, gated paper levels, historical comparisons and a read-only agent dashboard.
- [x] Exercise all classifications, conflicting and duplicate evidence, missing or stale prices, risk vetoes, holdout isolation and API behaviour.
- [ ] Regenerate archives on audited histories. Evaluate the combined policy prospectively, including bearish scenarios, calendar completeness and execution costs. Keep broker access disabled.

## Stage 14 · TradeVision Copilot

- [x] Connect structured retrieval, follow-up questions, evidence, charts, paper portfolio isolation and forecast review.
- [x] Add eight hypothetical shocks, three residual scenarios and sample, variation and extrapolation checks.
- [x] Verify API behaviour, example routing, mocked provider fallback, responsive charts and sign-in prompting.
- [ ] Validate scenario stability on permitted market histories and verify optional provider deployments with operator credentials before use.

## Stage 15 · Virtual portfolio management

- [x] Add owner-scoped accounts, cash and position reconciliation, immutable terminal orders, next-bar fills, exits, fees, slippage, journal, allocation and benchmark comparison.
- [x] Add risk budgets, volatility and common-return checks, daily and drawdown gates and emergency suspension.
- [x] Connect validated, fresh research to opt-in, deduplicated paper entries. Keep broker trading disabled.
- [x] Add event monitoring, IST reports, browser preferences and owner-bound optional SMTP and Telegram notices.
- [x] Check migrations, calculations, market timing, risk controls, privacy, simulated notification delivery and responsive account workflows.
- [ ] Verify with the operator's permitted price and calendar feeds. Validate the execution policy prospectively. Test live notification destinations only after explicit setup.

## Research UI · 2027-01-01

- [x] Compare two daily CSV histories locally with matched dates, rebased charts, rolling correlation, beta and CSV export.
- [x] Add dashboard breadth horizons, a distribution ring and research links.
- [x] Exercise mobile and desktop layouts, theme switching, invalid selections and disjoint histories.
