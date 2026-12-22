# Development log

## 2026-12-22 · Stage 1

Started from an empty GitHub repository. Added the architecture and research plan, API probes, frontend status view, container definitions and CI in separate commits.

Local verification used native processes because this workspace lacked a Docker daemon. PostgreSQL 16 with pgvector and Redis ran on loopback. The production Next.js build served the homepage and forwarded /api/health to FastAPI. The smoke script checked the homepage, direct API and proxied response.

Four readiness tests passed, including separate and combined failures. Ruff, TypeScript and ESLint checks passed. Chromium displayed healthy status at 390 px and 1280 px without horizontal overflow. Stopping Redis and refreshing produced HTTP 503 with only Redis offline. Research imports included scikit-learn, XGBoost and LightGBM.

The [GitHub Actions workflow](https://github.com/ompatil279/tradevision/actions/workflows/ci.yml) verifies a clean install, Compose build, container startup and smoke test on Ubuntu.
