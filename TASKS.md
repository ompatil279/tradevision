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

Next planned work is Stage 6, global intelligence. Entitlement-dependent data coverage remains open in Stage 4.
