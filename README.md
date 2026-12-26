# TradeVision AI

TradeVision AI is a locally runnable financial research platform in development for Indian stocks, NIFTY, BANK NIFTY, gold, silver, other commodities and global markets. The goal is to test whether historical prices, company fundamentals, news, geopolitical events and macroeconomic data improve forecasts over simple benchmarks.

**Stage 2** adds a responsive dashboard and 17 related pages. On the Stage 2 demo pages, prices, candles, forecasts, performance figures, events and holdings are synthetic examples. The assistant uses sample lookups, paper orders are session-only and the backtest illustrates buy and hold. No live feed, pretrained forecasting model or broker connection ships with the demo.

**Step 3** adds a private workspace in Settings. Register there to manage saved lists, portfolios, paper trades and alert rules. Demo pages stay separate. See the [API guide](docs/API.md).

**Step 6** adds [Global Markets](http://127.0.0.1:3000/global) with a dated India pre-market report, an interactive map, five rolling horizons, lead-lag analysis, regimes and a release calendar. Stored mode needs imports. Select Demo to explore synthetic data. See [sources, commands and methodology](docs/GLOBAL.md).

**Step 7** adds [News](http://127.0.0.1:3000/news) and a stored-news panel on the homepage. Run `docker compose --profile news up -d --build --wait` after initializing .env to start automatic RSS collection and local FinBERT. The first run downloads around 112 MB of model files. Other pages retain their labelled demonstrations. Read the [source list, access requirements and score definitions](docs/NEWS.md).

**Step 8** adds [Geopolitical Intelligence](http://127.0.0.1:3000/geopolitics). After initializing .env run `docker compose --profile geo up -d --build --wait` for news, USGS, Federal Register monitoring and local MiniLM. Event studies need authorised closing prices. Read the [index formula, archive schema and benchmarks](docs/GEOPOLITICS.md).

**Step 9** adds [Gold and Silver](http://127.0.0.1:3000/metals). After startup run `docker compose exec backend python -m backend.metal_data public` for public quotes, monthly averages, FX and macro data. Read the [metals guide](docs/METALS.md) for MCX, physical demand, historical spot closes and five training horizons. This page uses stored data only.

**Step 10** adds [Stock Screener](http://127.0.0.1:3000/screener) and [Fundamental Analysis](http://127.0.0.1:3000/fundamental). After startup run `docker compose exec backend python -m backend.disclosures` for 16 sourced entries across three NSE companies. See [filing coverage, import format and calculations](docs/EQUITIES.md).

**Step 11** adds [experimental forecasts](http://127.0.0.1:3000/predictions). Import authorised history and run `docker compose run --rm --build trainer --asset "NIFTY 50"` for all four horizons. See [eligibility, baselines and validation](docs/PREDICTIONS.md).

**Step 12** adds [Backtesting](http://127.0.0.1:3000/backtesting) and [Prediction History](http://127.0.0.1:3000/history). Follow the [replay guide](docs/BACKTESTING.md) to import authorised data, evaluate the Step 11 models and provide dated execution terms.

**Step 13** adds [AI Decisions](http://127.0.0.1:3000/decisions). Inspect twelve research agents, conflicting evidence, calendar risks and validation checks. Read the [research protocol](docs/DECISIONS.md) to refresh Step 12 snapshots and understand abstentions.

**Step 14** adds [TradeVision Copilot](http://127.0.0.1:3000/assistant). Ask about stored evidence, check paper portfolio concentration or simulate eight hypothetical shocks. Read the [Copilot guide](docs/COPILOT.md) for assumptions, privacy and optional cloud or Ollama setup.

**Step 15** adds [Paper Trading](http://localhost:3000/paper), [Portfolio](http://localhost:3000/portfolio) and [Alerts](http://localhost:3000/alerts) with configurable virtual capital starting at ₹1,00,000, risk checks, a journal, opt-in validated strategy simulation and scheduled reports. Read the [paper guide](docs/PAPER.md) before choosing the execution feed. No real-money execution is available.

## Market explorer and portfolio tools

Open [Market explorer](http://127.0.0.1:3000/explore) to review stored daily bars or combine annual CSVs privately in your browser. Inspect historical candles, drawdowns, missing years and monthly returns. The dashboard also includes demo market breadth, Portfolio shows paper exposure by sector and Backtesting ranks models within a replay. See the [explorer guide](docs/EXPLORER.md) for file formats, calculations and tests.

Inspect [FII and DII flows](docs/EXPLORER.md#institutional-activity) and compare [options snapshots](http://127.0.0.1:3000/options) by expiry and strike with the [CSV guide](docs/OPTIONS.md). You can also compare [news sources](docs/NEWS.md#compare-coverage-and-conflicting-reports), investigate [event exposures](docs/GEOPOLITICS.md#investigate-potential-exposures) and [stress-test paper holdings](docs/PAPER.md#test-hypothetical-portfolio-changes).

## Explore the dashboard

- Select a ticker or press Ctrl+K (Command+K on macOS) to find an instrument. Choose candles or a line, switch timeframes, drag to pan, scroll to zoom and reset the chart. Press Escape to leave expanded mode.
- Star instruments in Markets to edit the watchlist. Choose a heatmap tile to open a filtered screener. Theme, sidebar preference, selected instrument, watchlist and demo alert rules are saved in this browser.
- Use Settings to preview loading, empty, error and stale states. Its service checks query the real local API every 30 seconds.
- To run only the demo with Node 24, use the commands below from the repository root. Settings will show the API offline until the backend starts.

```sh
cd frontend
npm ci
npm run dev
```

## Start the full stack locally

Install Git and start Docker Desktop with Linux containers or Docker Engine with Compose v2 supporting --wait. Allow ports 3000 and 8000 on loopback. Run these commands in PowerShell or a POSIX shell.

```sh
git clone https://github.com/ompatil279/tradevision.git
cd tradevision
python backend/init_env.py
docker compose up -d --build --wait
docker compose ps
```

The Python 3 initializer creates a random local password only if .env is absent. Alternatively copy .env.example to .env and supply your own random alphanumeric POSTGRES_PASSWORD. Existing volumes must keep their original password. Keep this development stack private.

Open the [homepage](http://127.0.0.1:3000), [readiness endpoint](http://127.0.0.1:8000/health) or [interactive API docs](http://127.0.0.1:8000/docs). A successful check returns

```json
{"status":"ok","postgres_vector":true,"redis":true}
```

Check the full path with Python 3 if installed.

```sh
python scripts/smoke.py
```

To see failure reporting, run `docker compose stop redis`, open [Settings](http://127.0.0.1:3000/settings), click Refresh and expect Redis offline. Run `docker compose start redis` and refresh again. For diagnostics use `docker compose logs --tail=80`. Stop with `docker compose down`. This keeps PostgreSQL data. Restart from the project directory with `docker compose up -d --build --wait`.

If PostgreSQL already has a data volume, changing .env alone will not reset its password. Restore the original value or rotate the database credentials together. For a missing vector extension on an existing pgvector database, run `docker compose exec postgres psql -U tradevision -d tradevision -c "CREATE EXTENSION IF NOT EXISTS vector;"`.

## Inside the repository

| Directory | Responsibility |
|---|---|
| frontend | Next.js, TypeScript, Tailwind, shadcn/ui Button, Lucide and TanStack Query. Lightweight Charts renders prices and volume. Apache ECharts compares institutional activity. |
| backend | FastAPI, Pydantic, SQLAlchemy, psycopg and Redis client |
| infrastructure | PostgreSQL initialization. Root Compose connects all four services. |
| machine_learning | Separate CPU research dependencies. PyTorch is deferred until a model requires it. |
| data_pipeline and agents | Ingestion and decision support module guides |
| tests and scripts | Unit tests and end-to-end smoke check |
| docs | Development conventions and verification commands |

Read the [architecture](ARCHITECTURE.md), [16-stage roadmap](ROADMAP.md), [task checklist](TASKS.md), [development log](DEVELOPMENT_LOG.md) and [contributing guide](docs/DEVELOPMENT.md).

## Stored market data

Open [Stored data](http://127.0.0.1:3000/data) or follow the link from Markets. The [market data runbook](docs/MARKET_DATA.md) covers reference downloads, authorized OHLCV files, optional Kite access and source limitations. The database starts empty.

## Technical studies

Open Technical Analysis → Open stored market data, choose an imported candle series and select an indicator. Daily data supports completed weeks and months. Use Level or Trend line to annotate the chart. The [methods and API guide](docs/API.md#stored-technical-analysis) explains evidence scoring, time cutoffs and limits. Public reference rates alone cannot populate a candle chart.
