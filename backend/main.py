import logging
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Response
from pydantic import BaseModel
from redis import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .api import install_errors, router
from .copilot import router as copilot_router
from .decision_api import router as decision_router
from .equity_api import router as equity_router
from .forecast_api import router as forecast_router
from .geo_api import router as geo_router
from .global_api import router as global_router
from .market import market
from .metal_api import router as metal_router
from .news import router as news_router
from .paper_api import router as paper_router
from .replay_api import router as replay_router
from .storage import cache, db
from .technical import technical

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        yield
    finally:
        cache.close()
        db.dispose()


app = FastAPI(title="TradeVision AI", version="1.0.0", lifespan=lifespan)
install_errors(app)
app.include_router(router, prefix="/api/v1")
app.include_router(market, prefix="/api/v1")
app.include_router(technical, prefix="/api/v1")
app.include_router(geo_router, prefix="/api/v1")
app.include_router(global_router, prefix="/api/v1")
app.include_router(news_router, prefix="/api/v1")
app.include_router(metal_router, prefix="/api/v1")
app.include_router(equity_router, prefix="/api/v1")
app.include_router(forecast_router, prefix="/api/v1")
app.include_router(replay_router, prefix="/api/v1")
app.include_router(decision_router, prefix="/api/v1")
app.include_router(copilot_router, prefix="/api/v1")
app.include_router(paper_router, prefix="/api/v1")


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
