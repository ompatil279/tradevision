"""Check the web page and both readiness routes against a running stack."""

import json
from urllib.request import urlopen


def get(path: str) -> bytes:
    with urlopen(f"http://127.0.0.1:{path}", timeout=10) as response:
        return response.read()


if b"TradeVision AI" not in get("3000/"):
    raise SystemExit("Unexpected homepage")
for path in ("8000/health", "3000/api/health"):
    if json.loads(get(path)) != {
        "status": "ok",
        "postgres_vector": True,
        "redis": True,
    }:
        raise SystemExit(f"Unexpected health result from {path}")
print("Homepage, API, proxy, PostgreSQL/pgvector and Redis are ready.")
