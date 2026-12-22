"""One provider and one price basis per response. Revisions are ranked at cutoff."""

import itertools
import json
import os
from datetime import date, time, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, Field
from sqlalchemy import func, select, union_all

from . import models as m
from .auth import DB, Input
from .feeds import MINUTES

market = APIRouter(prefix="/market", tags=["Market data"])


class Selection(Input):
    asset_id: int = Field(gt=0)
    source: str = Field(min_length=1, max_length=128)
    timeframe: Literal["1d", "1w", "1mo", "1m", "5m", "15m", "30m", "1h"] = "1d"
    as_of: AwareDatetime | None = None
    basis: Literal["raw", "adjusted"] = "raw"
    limit: int = Field(default=250, ge=1, le=6000)


def holidays(exchange):
    return {
        date.fromisoformat(v)
        for v in json.loads(os.environ.get("MARKET_HOLIDAYS") or "{}").get(exchange, [])
    }


def session_status(exchange, local):
    if exchange not in {"NSE", "BSE"}:
        return "unknown"
    if local.weekday() >= 5 or local.date() in holidays(exchange):
        return "closed"
    return "scheduled open" if time(9, 15) <= local.time() < time(15, 30) else "closed"


def gaps(bars, frame, zone, closed):
    dates = [b["observed_at"].astimezone(zone) for b in bars]
    count = 0
    for a, b in itertools.pairwise(dates):
        if frame == "1d":
            t = a.date() + timedelta(days=1)
            while t < b.date():
                if t.weekday() < 5 and t not in closed:
                    count += 1
                t += timedelta(days=1)
        elif a.date() == b.date():
            count += max(0, int((b - a).total_seconds() // (60 * MINUTES[frame])) - 1)
    return count


def aggregate(bars, frame, zone, cutoff):
    buckets = {}
    for bar in bars:
        day = bar["observed_at"].astimezone(zone).date()
        key = day.isocalendar()[:2] if frame == "1w" else (day.year, day.month)
        buckets.setdefault(key, []).append(bar)
    current = cutoff.astimezone(zone).date()
    buckets.pop(
        current.isocalendar()[:2] if frame == "1w" else (current.year, current.month),
        None,
    )
    result = []
    for group in buckets.values():
        last = group[-1].copy()
        last.update(
            open=group[0]["open"],
            high=max(r["high"] for r in group),
            low=min(r["low"] for r in group),
            volume=sum(r["volume"] for r in group)
            if all(r["volume"] is not None for r in group)
            else None,
        )
        for field in ["available_at", "published_at", "ingested_at"]:
            last[field] = max(r[field] for r in group)
        result.append(last)
    return result


def series(conn, f):
    cutoff = f.as_of or m.now()
    if cutoff > m.now():
        raise HTTPException(422, "Future cutoffs are unavailable")
    asset = conn.get(m.Asset, f.asset_id)
    if not asset:
        raise HTTPException(404, "Asset not found")
    exchange = conn.get(m.Exchange, asset.exchange_id)
    zone = ZoneInfo(exchange.timezone)
    provider = conn.scalar(select(m.Provider).filter_by(name=f.source))
    if not provider:
        raise HTTPException(404, "Source not found")
    aggregate_daily = f.timeframe in {"1w", "1mo"}
    frame = "1d" if aggregate_daily else f.timeframe
    model = m.HistoricalPrice if frame == "1d" else m.IntradayCandle
    stmt = (
        select(model)
        .where(
            model.asset_id == asset.id,
            model.source == f.source,
            model.timeframe == frame,
            model.observed_at <= cutoff,
            model.published_at <= cutoff,
            model.available_at <= cutoff,
        )
        .order_by(model.observed_at.desc(), model.available_at.desc())
        .limit(10000 if aggregate_daily else f.limit)
    )
    from sqlalchemy.dialects.postgresql import distinct_on

    rows = conn.scalars(stmt.ext(distinct_on(model.observed_at))).all()
    bars = []
    for r in reversed(rows):
        if f.basis == "adjusted" and r.adjusted_close is None:
            raise HTTPException(422, "Adjusted close missing. No inferred adjustments.")
        factor = r.adjusted_close / r.close if f.basis == "adjusted" else 1
        bars.append(
            {
                **{
                    k: getattr(r, k)
                    for k in (
                        "observed_at",
                        "published_at",
                        "available_at",
                        "ingested_at",
                    )
                },
                **{
                    k: float(getattr(r, k) * factor)
                    for k in ("open", "high", "low", "close")
                },
                "volume": float(r.volume) if r.volume is not None else None,
            }
        )
    missing = gaps(bars, frame, zone, holidays(exchange.code))
    if aggregate_daily:
        bars = aggregate(bars, f.timeframe, zone, cutoff)[-f.limit :]
    latest = bars[-1] if bars else None
    ttl = {"1d": 96 * 60, "1w": 14 * 1440, "1mo": 62 * 1440}.get(
        f.timeframe, MINUTES[frame] * 3
    )
    return {
        "asset_id": asset.id,
        "symbol": asset.symbol,
        "source": f.source,
        "mode": provider.mode,
        "timezone": exchange.timezone,
        "exchange": exchange.code,
        "currency": asset.currency,
        "timeframe": f.timeframe,
        "basis": f.basis,
        "as_of": cutoff,
        "session": session_status(exchange.code, cutoff.astimezone(zone)),
        "suspected_gaps": missing,
        "stale": latest is None
        or cutoff - latest["observed_at"] > timedelta(minutes=ttl),
        "latest": latest,
        "bars": bars,
    }


@market.get("/series")
def bars(conn: DB, selection: Annotated[Selection, Query()]):
    return series(conn, selection)


@market.get("/coverage")
def coverage(
    conn: DB,
    q: str = "",
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    def summary(t):
        return select(
            t.asset_id,
            t.source,
            t.timeframe,
            func.min(t.observed_at).label("first"),
            func.max(t.observed_at).label("last"),
            func.count(func.distinct(t.observed_at)).label("count"),
        ).group_by(t.asset_id, t.source, t.timeframe)

    data = union_all(summary(m.HistoricalPrice), summary(m.IntradayCandle)).subquery()
    stmt = (
        select(data, m.Asset.symbol, m.Provider.mode, m.Exchange.code)
        .join(m.Asset, m.Asset.id == data.c.asset_id)
        .join(m.Provider, m.Provider.name == data.c.source)
        .join(m.Exchange, m.Exchange.id == m.Asset.exchange_id)
        .where(m.Asset.symbol.icontains(q, autoescape=True))
        .order_by(m.Asset.symbol, data.c.asset_id, data.c.source, data.c.timeframe)
        .offset(offset)
        .limit(limit + 1)
    )
    rows = [dict(r) for r in conn.execute(stmt).mappings()]
    return {
        "items": rows[:limit],
        "next_offset": offset + limit if len(rows) > limit else None,
    }


@market.get("/sources")
def sources(conn: DB):
    return [
        {
            "name": name,
            "key_required": name == "kite",
            "configured": name != "kite"
            or bool(os.getenv("KITE_API_KEY") and os.getenv("KITE_ACCESS_TOKEN")),
            "last_ingestion": conn.scalar(
                select(func.max(table.ingested_at)).where(table.source == name)
            ),
        }
        for name, table in [
            ("frankfurter", m.EconomicIndicator),
            ("treasury", m.EconomicIndicator),
            ("kite", m.HistoricalPrice),
        ]
    ]
