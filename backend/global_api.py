from collections import defaultdict
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from . import models as m
from .auth import DB
from .global_data import CAT, IST
from .global_demo import demo
from .global_engine import WINDOWS, Point, analyse, briefing, premarket
from .market import holidays
from .metal_data import spot_closes

router = APIRouter(prefix="/global", tags=["Global intelligence"])
ALIASES = {name.upper(): key for key, (name, *_) in CAT.items()} | {
    "S&P500": "SPX",
    "NASDAQ": "NASDAQ",
    "NIFTY": "NIFTY",
    "NIFTY50": "NIFTY",
    "CBOE VIX": "VIX",
    "GIFT NIFTY": "GIFT",
}


def read_inputs(conn, cutoff, *, grouped=False):
    # Do not splice series from different vendors, exchanges or contract bases.
    groups = defaultdict(lambda: defaultdict(list))
    schedules = {}

    def known(table):
        return (
            table.observed_at <= cutoff,
            table.available_at <= cutoff,
            table.published_at <= cutoff,
        )

    def add(k, source, row, value, timing):
        if k in CAT:
            groups[k][source].append(
                Point(
                    row.observed_at,
                    row.published_at,
                    row.available_at,
                    float(value),
                    source,
                    timing,
                )
            )

    for r in spot_closes(conn, cutoff):
        add(
            r.series.removesuffix("_SPOT"),
            " · ".join(filter(None, (r.source, r.instrument, "USD/troy oz"))),
            r,
            r.value,
            r.timing,
        )
    g = m.GlobalObservation
    for r in conn.scalars(select(g).where(*known(g)).order_by(g.available_at)):
        if r.scheduled_for is not None:
            schedules[r.series, r.source, r.observed_at] = r
        else:
            add(r.series, r.source, r, r.value, r.timing)
    e = m.EconomicIndicator
    for r in conn.scalars(select(e).where(*known(e), e.series.in_(list(CAT)))):
        if r.unit == CAT[r.series][2]:
            add(
                r.series,
                r.source,
                r,
                r.value,
                "retrieved" if r.source in {"treasury", "frankfurter"} else "exact",
            )
    inst = m.InstitutionalActivity
    for r in conn.scalars(select(inst).where(*known(inst), inst.currency == "INR")):
        add(r.institution.upper(), r.source, r, r.net_value / 10000000, "exact")
    t = m.HistoricalPrice
    stmt = (
        select(t, m.Asset.symbol, m.Asset.kind, m.Exchange.code, m.Provider.mode)
        .join(m.Asset, t.asset_id == m.Asset.id)
        .join(m.Exchange, m.Asset.exchange_id == m.Exchange.id)
        .join(m.Provider, m.Provider.name == t.source)
        .where(
            *known(t),
            t.timeframe == "1d",
            m.Provider.mode != "simulated",
            m.Asset.kind.in_(["index", "volatility", "fx"]),
        )
    )
    for r, symbol, kind, exchange, mode in conn.execute(stmt):
        k = ALIASES.get(symbol.upper(), symbol.upper())
        if k in CAT and CAT[k][1] in {"Equities", "Currencies", "Volatility"}:
            add(
                k,
                f"{r.source} · {exchange} · {mode}",
                r,
                r.close,
                "retrieved" if r.source == "kite" else "exact",
            )
    if grouped:
        return groups
    data = {}
    for key, sources in groups.items():
        data[key] = max(
            sources.values(),
            key=lambda points: (
                max(p.observed for p in points),
                len(points),
                points[0].source,
            ),
        )
    upcoming = [
        {
            "key": r.series,
            "source": r.source,
            "time": r.scheduled_for,
            "scheduled": True,
            "value": None,
        }
        for r in schedules.values()
        if cutoff < r.scheduled_for <= cutoff + timedelta(days=30)
    ]
    return data, upcoming


def calendar(data, upcoming, cutoff):
    released = []
    for key, points in data.items():
        if CAT[key][1] not in {"Macro", "Policy", "Liquidity"}:
            continue
        seen = set()
        for p in sorted(points, key=lambda x: x.known):
            if p.known > cutoff:
                continue
            released.append(
                {
                    "key": key,
                    "time": p.published,
                    "scheduled": False,
                    "value": p.value,
                    "source": p.source,
                    "timing": p.timing,
                    "period": p.observed,
                    "revision": p.observed in seen,
                }
            )
            seen.add(p.observed)
    return (
        sorted(upcoming, key=lambda x: x["time"])[:10]
        + sorted(released, key=lambda x: x["time"], reverse=True)[:12]
    )


@router.get("/report")
def report(
    conn: DB,
    day: date | None = None,
    focus: str = Query("SPX", max_length=40),
    window: int = 90,
    mode: Literal["stored", "demo"] = "stored",
):
    """Global snapshot and Indian pre-open note. Before 08:45 IST, cap at now."""
    now = m.now().astimezone(IST)
    day = day or now.date()
    if day > now.date() or day.year < 1980 or window not in WINDOWS or focus not in CAT:
        raise HTTPException(422, "Unknown series, window or report date")
    cutoff = min(premarket(day), now)
    simulated = mode == "demo"
    data, upcoming = demo(cutoff) if simulated else read_inputs(conn, cutoff)
    result = analyse(data, cutoff, focus, window)
    result["demo"] = simulated
    result["calendar"] = calendar(data, upcoming, cutoff)
    result["closed"] = day.weekday() >= 5 or day in holidays("NSE")
    result["report"] = briefing(result)
    if result["closed"]:
        result["report"].insert(
            1, "Weekend or configured NSE holiday. No regular session assumed."
        )
    return result
