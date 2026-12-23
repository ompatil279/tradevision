# Development guide

Use Python 3.12, Node 24 and npm. From the root on Linux or macOS run the following checks. On PowerShell replace the activation line with `.venv\Scripts\Activate.ps1`.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt -r tests/requirements.txt
python -m pytest -q
ruff check backend scripts tests
ruff format --check backend scripts tests
cd frontend
npm ci
npm run check
npm run build
cd ..
```

For research only, install `python -m pip install -r machine_learning/requirements.txt` in a separate Python 3.12 environment. Use CPU packages first. LightGBM may need the system OpenMP runtime. Keep training dependencies out of the API container.

For web development start the stack as in the README, run `docker compose stop frontend`, then run `npm run dev` from frontend after npm ci. Next.js defaults to the local API. Set API_ORIGIN before building to change the rewrite target. For a standalone API supply DATABASE_URL using the postgresql+psycopg scheme and REDIS_URL pointing to reachable stores, initialize the extension with infrastructure/init.sql and run `python -m uvicorn backend.main:app --reload`. Compose keeps storage ports internal.

## Review checklist

- Use strict TypeScript, ESLint and accessible controls. Label illustrative data and keep missing values distinct from zero.
- Use typed Python boundaries, Pydantic response contracts, Ruff formatting and parameterized SQL. Keep blocking clients off the async event loop.
- Handle known dependency errors separately. Use 503 for unavailable services, 422 for invalid inputs and generic 500 responses for unexpected errors. Keep stack traces server-side.
- Use Uvicorn access logs and service-level warnings. Never log credentials, connection URLs, tokens or private portfolio data. Review logs before sharing.
- Include success and failure tests. Run scripts/smoke.py against the running stack after integration changes. Keep CI independent of market credentials.
- Keep commits focused, update TASKS.md and DEVELOPMENT_LOG.md, and record assumptions that affect evaluation or reproducibility.

## Browser regression check

Start the production frontend on port 3000 or run the full Compose stack. Use a second terminal with the Python environment active. The browser check uses a fresh Chromium context. It exercises demo controls and stored API pages. Run the local API, PostgreSQL and Redis alongside the frontend.

```sh
python -m pip install playwright
python -m playwright install chromium
python scripts/browser_check.py
```

Set CHROMIUM_PATH to use an existing Chromium executable. Run npm run check and npm run build sequentially because Next regenerates the type directory during a build.


To include the stored chart checks, start with an empty disposable database. Run `TV_TEST_DB=1 TV_TEST_FINBERT=1 TV_TEST_MINILM=1 sh scripts/check_database.sh` with the disposable database and Redis URLs. The model tests need access to pinned model downloads or a populated cache. Start FastAPI against that same test database and the production frontend, then use `TV_TEST_DB=1 python scripts/browser_check.py`. This extra check uses the simulated TEST candles written by test_market. Never point the test suite at a production database.
