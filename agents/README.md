# Decision agents

The research agents run inside FastAPI and the existing offline trainer. This keeps PostgreSQL access, packaging and the model runtime separate.

- [Offline evidence profiles](../machine_learning/evidence.py) define eight specialist feature sets and estimate out-of-sample associations.
- [Agent orchestration](../backend/decisions.py) creates structured findings for all twelve roles, groups evidence and enforces risk limits.
- [Stored observations](../backend/observations.py) provide descriptive context when replay evidence is unavailable.
- [Read-only API](../backend/decision_api.py) checks the snapshot against current prices and release schedules.
- [Dashboard](../frontend/components/decisions.tsx) exposes each decision and its limitations.

See [the research protocol](../docs/DECISIONS.md) for the setup and tests. No agent holds trading authority.
