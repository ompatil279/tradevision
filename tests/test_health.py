import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from redis import RedisError
from sqlalchemy.exc import SQLAlchemyError

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://localhost/test")
os.environ.setdefault("REDIS_URL", "redis://localhost")

from backend import main  # noqa: E402


@pytest.mark.parametrize(
    "database,redis", [(True, True), (False, True), (True, False), (False, False)]
)
def test_readiness(database, redis):
    with (
        patch.object(
            main,
            "check_database",
            side_effect=[True if database else SQLAlchemyError("private")],
        ),
        patch.object(
            main.cache, "ping", side_effect=[True if redis else RedisError("private")]
        ),
        TestClient(main.app) as client,
    ):
        assert client.get("/live").status_code == 200
        result = client.get("/health")
        ready = database and redis
        assert result.status_code == (200 if ready else 503)
        assert result.headers["cache-control"] == "no-store"
        assert result.json() == {
            "status": "ok" if ready else "degraded",
            "postgres_vector": database,
            "redis": redis,
        }
