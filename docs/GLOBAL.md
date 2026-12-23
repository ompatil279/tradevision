# Global intelligence and the India pre-market brief

Start the stack using the [README](../README.md). Open [Global Markets](http://127.0.0.1:3000/global). Stored mode reads the local database. Select Demo for a repeatable simulated scenario with 54 series. It generates a sample relative to the requested date and never writes to storage. Different demo dates are independent illustrations.

Choose a report date and click a market centre or a table row to inspect its source and timestamps. Select a heatmap cell to change the instrument and horizon, then inspect the rolling plot and signed lags. Save report exports the India brief with its cutoff, coverage, upcoming events, possible transmission channels and demo status.

## Collect observations

Run imports explicitly from the repository root after starting Compose. Refresh the report afterwards. Commands below use the default lookback of 1,200 days. Restrict individual downloads with e.g. `--start 2025-01-01 --end 2025-01-10`. Date filters refer to the observation period. Source coverage and rate limits apply.

```sh
docker compose exec backend python -m backend.global_data catalog
docker compose exec backend python -m backend.global_data treasury
docker compose exec backend python -m backend.global_data real
docker compose exec backend python -m backend.global_data fed
docker compose exec backend python -m backend.global_data bls
docker compose exec backend python -m backend.global_data worldbank
docker compose exec backend python -m backend.global_data frankfurter
docker compose exec backend python -m backend.global_data vix
```

| Feed | What is imported |
|---|---|
| [Treasury](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed) | Nominal par yields at 2, 5, 10 and 30 years. The real feed takes TIPS yields at 5, 10 and 30 years. |
| [New York Fed](https://markets.newyorkfed.org/static/docs/markets-api.html) | Effective federal funds rate and target corridor on each available effective date |
| [BLS](https://www.bls.gov/developers/api_signature.htm) | Recent US CPI-U unadjusted, year-over-year inflation computed as 100 × (CPI / same-month CPI one year earlier − 1), and seasonally adjusted unemployment. The first year can lack a comparison. |
| [World Bank](https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG) | India annual real GDP growth, separate from quarterly GDP |
| [Frankfurter](https://frankfurter.dev/) | USD/INR reference rate |
| [Cboe](https://www.cboe.com/tradable_products/vix/vix_historical_data) | VIX daily close |

For [FRED vintage history](https://fred.stlouisfed.org/docs/api/fred/series_observations.html), put FRED_API_KEY in the untracked .env and run the following. Check usage and redistribution rights before enabling any feed.

```sh
docker compose up -d --wait backend
docker compose exec backend python -m backend.global_data fred --series SPX
```

Repeat with NASDAQ, DJIA, VIX, WALCL, M2, RRP, ECB, WTI, BRENT, USGDP, UNRATE, USCPI, EFFR, REAL10Y or US10Y. Liquidity indicators use individual balance sheets, money supply and overnight reverse repos in native units. No composite adds currencies together.

### Timestamped files

Use authorised CSV exports for NIFTY, GIFT NIFTY, Asian and European indices, DXY, India VIX, metals, RBI repo, PMI, Indian releases, FII/DII net flows and scheduled announcements, or for any other catalogue key. The catalogue prints accepted names and exact units. Give each source a stable identifier that distinguishes futures rolls, series bases and adjustments. Use one representative price per session, with the exchange's actual close time and UTC offset. For GIFT use consistent pre-open snapshots or settlements. Express rates as percentages, and flows as signed INR crore. Keep private files outside tracked source.

```sh
docker compose cp ./imports/global.csv backend:/tmp/global.csv
docker compose exec backend python -m backend.global_data csv --file /tmp/global.csv
```

Illustrative schema only. Do not import this sample into a real dataset.

```csv
series,source,unit,observed_at,published_at,available_at,value,scheduled_for
NIFTY,example,points,2025-01-02T15:30:00+05:30,2025-01-02T15:31:00+05:30,2025-01-02T15:32:00+05:30,24000,
INPMI,example,points,2025-01-01T00:00:00Z,2025-01-15T09:00:00Z,2025-01-15T09:10:00Z,,2025-02-03T05:00:00Z
INPMI,example,points,2025-01-01T00:00:00Z,2025-02-03T05:00:00Z,2025-02-03T05:01:00Z,51,
INPMI,example,points,2025-01-01T00:00:00Z,2025-02-04T05:00:00Z,2025-02-04T05:01:00Z,51.2,
```

For schedules use a stable observation identifier no later than announcement. Supply either a value or a scheduled time, never both. Revisions retain the same observation period and have a new availability time. Identical imports are idempotent. Conflicts at the same source, series, observation and availability fail the transaction. Schedule updates reuse the original identifier. The calendar shows up to ten known upcoming announcements within 30 days and twelve recent macro, policy and liquidity releases.

## Point-in-time contract

- GET `/api/v1/global/report?day=2025-02-04&focus=SPX&window=90&mode=stored` returns series, regime, breadth, matrix, lag pairs, rolling history, calendar and report. Defaults use today in India, SPX, 90 sessions and stored data. GET `/api/v1/global-observations` exposes paginated vintage records.
- The cutoff is 08:45 Asia/Kolkata, capped at the current time. A release is eligible only once observed, published and available. Ingestion records local receipt separately. Historical replay assumes the supplied vendor availability timestamps are trustworthy. Weekends and configured NSE holidays receive a warning.
- Exact files preserve supplied publication times. Sources without release timestamps use retrieval as a conservative upper bound for publication and availability. Imports after the cutoff appear in the next eligible report. A bulk download today cannot recreate past knowledge. FRED date-only vintage bounds use midnight following the vintage day in America/Chicago, including DST. This may defer a signal by one Indian session.
- Stage 4 non-simulated daily index, volatility and FX closes with matching symbols are eligible, along with unit-matched economic records and institutional INR records converted to crores. Per series, the source with the latest observation wins, then the longer history and source name break ties. No stitching. A new vendor can change historical coverage. Pin one provider per series for reproducible experiments.

## Reading the calculations

1. The reference clock uses up to 820 observed NIFTY close dates before the report day. Each target is the first published close relative to the previous observed close. The previous price must be available by that session’s cutoff, the close must follow it and be known by the next morning, and gaps over seven calendar days are excluded. Missing weekdays remain on the lag axis. They invalidate both adjacent returns and suppress the 20-session regime until the gap leaves the window. Configure NSE closures in MARKET_HOLIDAYS. Recorded special sessions are retained.
2. At each cutoff replay the newest known observation and its revisions. Use the last eligible move when several releases occur between sessions. A correction to the latest period produces a change from its prior vintage. An unchanged carry contributes no pair. Older revisions remain in storage. The snapshot compares the latest two distinct periods.
3. Prices, FX, CPI levels and liquidity use percentage returns from positive baselines. Yields and rates use basis points. Growth, inflation and unemployment use percentage-point differences. VIX and PMI use point differences. Flows use signed net amounts. Stale inputs are excluded from current screens using the per-series day limits in backend/global_data.py.
4. Each heatmap row compares a series against NIFTY. Pearson correlations require a full 7, 30, 90, 252 or 756-session window and at least five finite pairs with variation. One and three years approximate 252 and 756 sessions. Up to 60 rolling endpoints are returned. Positive lag k compares X at session t to NIFTY at t+k. Negative lag reverses the order. Both endpoints stay inside the window. Missing values remain missing.
5. Breadth is the percentage of advancing fresh foreign indices, awarding half credit for flat closes. It requires at least three and excludes GIFT and NIFTY. Risk-on starts at 65%, risk-off at 35% or lower. The middle range is mixed. The NIFTY 20-session return above 2% is bullish, below −2% bearish and otherwise sideways. Sample standard deviation of 20 log returns times √252 is low at or below 12% and high at or above 22%. Crisis requires at least 10% drawdown from the 21-close peak plus annualised volatility of at least 35% or fresh Cboe VIX of at least 40. These are configurable-in-code research heuristics.
6. Correlation and ordering alone cannot establish causality. Shared shocks, stale prices, overlapping overnight moves, small samples and searching multiple lags can generate spurious relationships. The brief describes possible Indian exposures. No causal identification, forecast accuracy or tradable edge has been demonstrated.

## Verification

Run `python -m pytest -q tests/test_global.py` with test dependencies installed. Use the repository disposable-database procedure for revision tests and `python scripts/browser_check.py` against the running stack with Playwright Chromium. Tests compare all 35 window/lag combinations against Python statistics, independently compute volatility, and exercise delayed data, DST, revision replay, pagination, inflation, regime boundaries, the UI and report export.

Map outlines are derived from [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) 1:110m land via world-atlas, projected equirectangularly. Market markers are approximate.
