"""Read a single immutable Stage 12 snapshot and apply current vetoes."""

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from . import models as m
from .auth import DB
from .decisions import decide
from .forecast_api import ASSETS, HORIZONS
from .global_data import IST
from .market import holidays
from .metal_data import METALS
from .observations import observations

router = APIRouter(tags=["Decision research"])


def end_of_horizon(asset, at, h):
    metal = asset in METALS
    closed = holidays("METALS" if metal else "NSE")
    local = at.astimezone(UTC if metal else IST)
    while h:
        local += timedelta(days=1)
        if local.weekday() < 5 and local.date() not in closed:
            h -= 1
    return local


def schedule(conn, now, until):
    g = m.GlobalObservation
    rows = conn.scalars(
        select(g)
        .where(
            g.scheduled_for.is_not(None),
            g.published_at <= now,
            g.available_at <= now,
            g.observed_at <= now,
        )
        .order_by(g.available_at, g.id)
    )
    latest = {(r.series, r.source, r.observed_at): r for r in rows}
    return sorted(
        [
            {"key": r.series, "time": r.scheduled_for, "source": r.source}
            for r in latest.values()
            if now < r.scheduled_for <= until
        ],
        key=lambda r: r["time"],
    )


def superseded(conn, asset, archive, now):
    info = archive["summary"]
    evidence = archive["evidence"]
    observed = datetime.fromisoformat(evidence["observed"])
    if now >= end_of_horizon(asset, observed, 1):
        return True
    if asset in METALS:
        t = m.MetalObservation
        q = select(t).where(
            t.series == asset + "_SPOT",
            t.timing == "exact",
            t.unit == "USD/troy oz",
            (t.source + " · " + t.instrument) == info["source"],
        )
        value = t.value
    else:
        t = m.HistoricalPrice
        q = (
            select(t)
            .join(m.Asset)
            .join(m.Exchange)
            .join(m.Provider, m.Provider.name == t.source)
            .where(
                m.Exchange.code == "NSE",
                m.Asset.symbol.in_([asset, asset.replace(" ", "")]),
                t.timeframe == "1d",
                t.source == info["source"],
                m.Provider.mode.in_(["live", "delayed", "eod"]),
            )
        )
        value = t.close
    last = conn.scalar(
        q.where(
            t.observed_at >= observed,
            t.observed_at <= now,
            t.published_at <= now,
            t.available_at <= now,
            value > 0,
        )
        .order_by(t.observed_at.desc(), t.available_at.desc(), t.id.desc())
        .limit(1)
    )
    return (
        last is None
        or last.observed_at != observed
        or float(getattr(last, value.key)) != evidence["price"]
    )


@router.get("/decisions")
def research(conn: DB, asset: str = "NIFTY 50", horizon: int = 1):
    if asset not in ASSETS or horizon not in HORIZONS:
        raise HTTPException(422, "Unsupported asset or horizon")
    now = datetime.now(UTC)
    v = m.ModelVersion
    record = conn.scalar(
        select(v)
        .where(
            v.source == "tv12",
            v.name == f"replay/{asset}/{horizon}",
            v.available_at <= now,
            v.published_at <= now,
        )
        .order_by(v.observed_at.desc(), v.id.desc())
        .limit(1)
    )
    archive = None
    changed = False
    until = end_of_horizon(asset, now, horizon)
    if record and record.metrics.get("evidence"):
        archive = {**record.metrics, "version": record.version}
        info = archive["summary"]
        if info["asset"] != asset or info["horizon"] != horizon:
            raise HTTPException(409, "Replay identity mismatch")
        changed = superseded(conn, asset, archive, now)
        if not changed:
            until = end_of_horizon(asset, record.observed_at, horizon)
    events = schedule(conn, now, until)
    return {
        "asset": asset,
        "horizon": horizon,
        "assets": ASSETS,
        "horizons": HORIZONS,
        "as_of": now,
        "version": record.version if record else None,
        "mode": "Research and paper trading only",
        "unit": "USD/troy oz"
        if asset in METALS
        else "points"
        if "NIFTY" in asset
        else "INR",
        **decide(
            archive,
            now,
            events,
            changed,
            None if archive else observations(conn, asset, now),
        ),
    }
