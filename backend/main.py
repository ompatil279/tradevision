import logging
import os
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Response
from pydantic import BaseModel
from redis import Redis, RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

log = logging.getLogger("uvicorn.error")
db = create_engine(
    os.environ["DATABASE_URL"],
    pool_timeout=2,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 2, "options": "-c statement_timeout=2000"},
)
cache = Redis.from_url(
    os.environ["REDIS_URL"],
    socket_connect_timeout=2,
    socket_timeout=2,
    retry=Retry(NoBackoff(), 0),
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        yield
    finally:
        cache.close()
        db.dispose()


app = FastAPI(title="TradeVision AI", lifespan=lifespan)


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    postgres_vector: bool
    redis: bool


@app.get("/live")
def live() -> dict[str, str]:
    return {"status": "alive"}


def check_database() -> bool:
    with db.connect() as conn:
        return conn.scalar(text("SELECT '[1,2]'::vector <-> '[1,2]'::vector")) == 0


@app.get("/health", responses={503: {"model": Health}})
def health(response: Response) -> Health:
    response.headers["Cache-Control"] = "no-store"
    try:
        database_ok = check_database()
    except SQLAlchemyError as exc:
        log.warning("Database probe failed (%s)", type(exc).__name__)
        database_ok = False
    try:
        redis_ok = bool(cache.ping())
    except RedisError as exc:
        log.warning("Redis probe failed (%s)", type(exc).__name__)
        redis_ok = False

    ready = database_ok and redis_ok
    if not ready:
        response.status_code = 503
    return Health(
        status="ok" if ready else "degraded",
        postgres_vector=database_ok,
        redis=redis_ok,
    )
