import hashlib
import logging
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, ConfigDict, Field, create_model
from redis import RedisError
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteError

from . import models as m
from .auth import DB, Identity, Input, audit, auth
from .events import changes, notify
from .storage import cache

router = APIRouter()
router.include_router(auth)
router.add_api_websocket_route("/ws", changes)
logger = logging.getLogger("uvicorn.error")


def install_errors(app):
    async def error(request: Request, exc: Exception):
        status, msg = 500, "Unexpected server error"
        if isinstance(exc, StarletteError):
            status, msg = exc.status_code, exc.detail
        elif isinstance(exc, RequestValidationError):
            status, msg = 422, "Invalid input"
        elif isinstance(exc, IntegrityError):
            status, msg = 409, "Conflicting record or invalid reference"
        elif isinstance(exc, (SQLAlchemyError, RedisError)):
            status, msg = 503, "Service unavailable"
        if status >= 500:
            logger.error("Request failed (%s)", type(exc).__name__)
        detail = {"code": status, "message": msg}
        if status == 422 and isinstance(exc, RequestValidationError):
            detail["fields"] = [
                {"field": ".".join(map(str, e["loc"])), "type": e["type"]}
                for e in exc.errors()
            ]
        return JSONResponse(
            {"error": detail}, status_code=status, headers={"Cache-Control": "no-store"}
        )

    for cls in [
        StarletteError,
        RequestValidationError,
        IntegrityError,
        SQLAlchemyError,
        RedisError,
        Exception,
    ]:
        app.add_exception_handler(cls, error)


class Filters(Input):
    offset: int = Field(0, ge=0, le=1000000)
    limit: int = Field(50, ge=1, le=500)
    asset_id: int | None = Field(None, gt=0)
    exchange_id: int | None = Field(None, gt=0)
    portfolio_id: int | None = Field(None, gt=0)
    source: str | None = Field(None, max_length=128)
    timeframe: str | None = Field(None, max_length=10)
    q: str | None = Field(None, max_length=100)
    start: AwareDatetime | None = None
    end: AwareDatetime | None = None
    as_of: AwareDatetime | None = None


Params = Annotated[Filters, Query()]


def page(conn, model, f, owner=None):
    if f.start and f.end and f.start > f.end:
        raise HTTPException(422, "Invalid time range")
    query = select(model)
    if owner is not None:
        query = query.where(model.owner_id == owner)
    for key in ("asset_id", "exchange_id", "portfolio_id", "source", "timeframe"):
        value = getattr(f, key)
        if value is not None:
            if not hasattr(model, key):
                raise HTTPException(422, "Unsupported filter")
            query = query.where(getattr(model, key) == value)
    if f.q:
        fields = [
            getattr(model, k).icontains(f.q, autoescape=True)
            for k in (
                "symbol",
                "name",
                "title",
                "series",
                "description",
                "metric",
                "entity",
                "strategy",
            )
            if hasattr(model, k)
        ]
        if not fields:
            raise HTTPException(422, "Search unavailable")
        query = query.where(m.sa.or_(*fields))
    if f.start:
        query = query.where(model.observed_at >= f.start)
    if f.end:
        query = query.where(model.observed_at <= f.end)
    if f.as_of:
        query = query.where(
            model.available_at <= f.as_of,
            (model.published_at <= f.as_of) | model.published_at.is_(None),
            model.observed_at <= f.as_of,
        )
    query = (
        query.order_by(
            model.observed_at.desc(), model.available_at.desc(), model.id.desc()
        )
        .offset(f.offset)
        .limit(f.limit + 1)
    )
    rows = list(conn.scalars(query))
    return {
        "items": rows[: f.limit],
        "next_offset": f.offset + f.limit if len(rows) > f.limit else None,
    }


def schema(model):
    fields = {}
    for c in model.__table__.columns:
        t = c.type.python_type
        fields[c.name] = (t | None if c.nullable else t, ...)
    return create_model(
        model.__name__ + "View", __config__=ConfigDict(from_attributes=True), **fields
    )


def fetch(conn, model, key, owner=None):
    query = select(model).where(model.id == key)
    if owner is not None:
        query = query.where(model.owner_id == owner)
    row = conn.scalar(query)
    if row is None:
        raise HTTPException(404, "Record not found")
    return row


def expose(model):
    """Generate typed, read-only routes for a closed allowlist of published tables."""
    private = issubclass(model, m.Owned)
    view = schema(model)
    collection = create_model(
        model.__name__ + "Page", items=(list[view], ...), next_offset=(int | None, ...)
    )
    path = "/" + model.__tablename__.replace("_", "-")
    if private:

        def listing(conn: DB, f: Params, identity: Identity):
            return page(conn, model, f, identity.owner_id)

        def detail(key: int, conn: DB, identity: Identity):
            return fetch(conn, model, key, identity.owner_id)
    else:

        def listing(conn: DB, f: Params):
            key = (
                "tv:v1:"
                + path
                + ":"
                + hashlib.sha256(f.model_dump_json().encode()).hexdigest()
            )
            try:
                cached = cache.get(key)
                if cached:
                    return collection.model_validate_json(cached)
            except (RedisError, ValueError):
                pass
            value = collection.model_validate(page(conn, model, f))
            try:
                cache.setex(key, 15, value.model_dump_json())
            except RedisError:
                pass
            return value

        def detail(key: int, conn: DB):
            return fetch(conn, model, key)

    for suffix, handler, output in [
        ("", listing, collection),
        ("/{key}", detail, view),
    ]:
        router.add_api_route(
            path + suffix,
            handler,
            response_model=output,
            tags=[path[1:]],
            name=handler.__name__ + "_" + model.__tablename__,
        )


for resource in (
    m.GlobalObservation,
    m.MetalObservation,
    m.Asset,
    m.Exchange,
    m.HistoricalPrice,
    m.IntradayCandle,
    m.CorporateAction,
    m.TechnicalIndicator,
    m.Fundamental,
    m.EconomicIndicator,
    m.Article,
    m.Sentiment,
    m.Event,
    m.InstitutionalActivity,
    m.Prediction,
    m.Outcome,
    m.ModelVersion,
    m.Backtest,
    m.Watchlist,
    m.Portfolio,
    m.PaperTrade,
    m.Alert,
    m.Provider,
    m.Audit,
):
    expose(resource)

Name = Annotated[str, Field(min_length=1, max_length=128)]
Price = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=8)]


class Watch(Input):
    name: Name
    asset_id: int = Field(gt=0)


class PortfolioInput(Input):
    name: Name
    currency: str = Field(pattern="^[A-Z]{3}$")
    cash: Decimal = Field(ge=0, max_digits=16, decimal_places=2)


class AlertInput(Input):
    asset_id: int = Field(gt=0)
    threshold: Price
    direction: Literal["above", "below"]
    enabled: bool = True


class Trade(Input):
    asset_id: int = Field(gt=0)
    portfolio_id: int = Field(gt=0)
    side: Literal["buy", "sell"]
    quantity: int = Field(gt=0, le=1000000, strict=True)
    price: Price


def finish(conn, tasks, row, action):
    conn.flush()
    audit(conn, row.owner_id, action, row)
    conn.commit()
    tasks.add_task(notify, row.owner_id, row.__tablename__)
    return row


def writable(model, body_type):
    path = "/" + model.__tablename__.replace("_", "-")
    view = schema(model)

    def create(body: body_type, conn: DB, identity: Identity, tasks: BackgroundTasks):
        if hasattr(body, "asset_id"):
            fetch(conn, m.Asset, body.asset_id)
        row = model(owner_id=identity.owner_id, **body.model_dump(), **m.local())
        conn.add(row)
        return finish(conn, tasks, row, "create")

    def remove(key: int, conn: DB, identity: Identity, tasks: BackgroundTasks):
        row = fetch(conn, model, key, identity.owner_id)
        conn.delete(row)
        finish(conn, tasks, row, "delete")

    router.add_api_route(
        path,
        create,
        methods=["POST"],
        status_code=201,
        tags=[path[1:]],
        response_model=view,
    )
    router.add_api_route(
        path + "/{key}", remove, methods=["DELETE"], status_code=204, tags=[path[1:]]
    )


for resource, body_type in [
    (m.Portfolio, PortfolioInput),
    (m.Watchlist, Watch),
    (m.Alert, AlertInput),
]:
    writable(resource, body_type)


@router.post(
    "/paper-trades",
    status_code=201,
    tags=["paper-trades"],
    response_model=schema(m.PaperTrade),
)
def simulate(body: Trade, conn: DB, identity: Identity, tasks: BackgroundTasks):
    """Record a user-priced simulation. No broker orders are sent."""
    p = conn.scalar(
        select(m.Portfolio)
        .where(
            m.Portfolio.id == body.portfolio_id,
            m.Portfolio.owner_id == identity.owner_id,
        )
        .with_for_update()
    )
    if not p:
        raise HTTPException(404, "Portfolio not found")
    asset = fetch(conn, m.Asset, body.asset_id)
    if p.currency != asset.currency:
        raise HTTPException(422, "Currency mismatch")
    cost = body.price * body.quantity
    if body.side == "buy":
        if cost > p.cash:
            raise HTTPException(409, "Insufficient paper cash")
        p.cash -= cost
    else:
        t = m.PaperTrade
        held = (
            conn.scalar(
                select(
                    func.sum(case((t.side == "buy", t.quantity), else_=-t.quantity))
                ).where(
                    t.portfolio_id == p.id,
                    t.owner_id == identity.owner_id,
                    t.asset_id == body.asset_id,
                )
            )
            or 0
        )
        if held < body.quantity:
            raise HTTPException(409, "Insufficient paper holdings")
        p.cash += cost
    trade = m.PaperTrade(
        owner_id=identity.owner_id, **body.model_dump(), **m.local("paper")
    )
    conn.add(trade)
    return finish(conn, tasks, trade, "simulate")
