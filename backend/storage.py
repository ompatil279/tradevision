import os

from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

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


def session():
    with Session(db, expire_on_commit=False) as conn:
        yield conn
