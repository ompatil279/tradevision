# TradeVision AI

TradeVision AI is a locally runnable financial research platform in development for Indian stocks, NIFTY, BANK NIFTY, gold, silver, other commodities and global markets. The goal is to test whether historical prices, company fundamentals, news, geopolitical events and macroeconomic data improve forecasts over simple benchmarks.

**Stage 2** adds a responsive dashboard and 17 related pages. All prices, candles, forecasts, performance figures, events and holdings are synthetic examples. The assistant uses sample lookups, paper orders are session-only and the backtest illustrates buy and hold. There is no live market feed, trained forecasting model or broker connection.

## Explore the dashboard

- Select a ticker or press Ctrl+K (Command+K on macOS) to find an instrument. Choose candles or a line, switch timeframes, drag to pan, scroll to zoom and reset the chart. Press Escape to leave expanded mode.
- Star instruments in Markets to edit the watchlist. Choose a heatmap tile to open a filtered screener. Theme, sidebar preference, selected instrument, watchlist and alert rules are saved in this browser.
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
cp .env.example .env
docker compose up -d --build --wait
docker compose ps
```

On PowerShell you can also use `Copy-Item .env.example .env`. Copy only once. Use a unique alphanumeric password in .env before the first start for a shared machine. Keep this development stack private.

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
| data_pipeline and agents | Reserved for ingestion and decision support |
| tests and scripts | Unit tests and end-to-end smoke check |
| docs | Development conventions and verification commands |

Read the [architecture](ARCHITECTURE.md), [16-stage roadmap](ROADMAP.md), [task checklist](TASKS.md), [development log](DEVELOPMENT_LOG.md) and [contributing guide](docs/DEVELOPMENT.md).
