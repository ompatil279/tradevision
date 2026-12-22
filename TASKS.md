# Implementation checklist

## Stage 1 · Architecture

- [x] Inspect the empty repository and initialize the monorepo on main.
- [x] Describe the project and all 16 stages with exit checks.
- [x] Install web, API and CPU research dependencies. Keep research packages separate from the API image.
- [x] Configure Compose, loopback ports, environment template, persistent PostgreSQL and pgvector initialization.
- [x] Connect the Next.js homepage to FastAPI and both stores. Report service failures independently.
- [x] Add logging, error handling, linting, typing, unit tests, smoke checks and GitHub Actions.
- [x] Run the production web build, API and real stores. Verify healthy responses and a Redis outage in Chromium.

## Stage 2 · Frontend backlog

- [ ] Agree on navigation and instrument page layouts.
- [ ] Implement accessible watchlists and chart panels with explicitly labeled fixture data.
- [ ] Test keyboard navigation, responsive layouts, loading, empty and error states.

Stages 3–16 are tracked in [ROADMAP.md](ROADMAP.md). No market signals or orders are enabled.
