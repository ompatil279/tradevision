"""Descriptive observations for a workspace without a replay. Never a signal."""

from datetime import timedelta
from statistics import mean

from sqlalchemy import select

from . import models as m
from .equity_api import known
from .fundamentals import company
from .geo_api import latest, risk
from .global_api import read_inputs
from .global_data import CAT
from .global_engine import valid
from .metal_api import inputs
from .metal_data import METALS, spot_closes
from .news import aggregate


def observations(conn, asset, now):
    items = {}

    def add(name, field, value, at, source, days):
        if value is not None:
            items[name] = {
                "at": at.isoformat(),
                "days": days,
                "sources": source,
                "field": field,
                "value": float(value),
                "skill": 0,
            }

    if asset in METALS:
        rows = [
            (r.source + " · " + r.instrument, r.observed_at, float(r.value))
            for r in spot_closes(conn, now)
            if r.series == asset + "_SPOT"
        ]
    else:
        ids = list(
            conn.scalars(
                select(m.Asset.id)
                .join(m.Exchange)
                .where(
                    m.Exchange.code == "NSE",
                    m.Asset.symbol.in_([asset, asset.replace(" ", "")]),
                )
            )
        )
        t = m.HistoricalPrice
        rows = [
            (r.source, r.observed_at, float(r.close))
            for r in conn.scalars(
                select(t)
                .join(m.Provider, m.Provider.name == t.source)
                .where(
                    t.asset_id.in_(ids),
                    *known(t, now),
                    t.timeframe == "1d",
                    m.Provider.mode.in_(["live", "delayed", "eod"]),
                    t.observed_at > now - timedelta(days=65),
                    t.close > 0,
                )
                .order_by(t.available_at, t.id)
            )
        ]
        d = m.Disclosure
        for scope in ("consolidated", "standalone"):
            filings = list(
                conn.scalars(
                    select(d)
                    .where(d.asset_id.in_(ids), d.scope == scope, *known(d, now))
                    .order_by(d.available_at, d.id)
                )
            )
            result = company(filings, [], "NSE", asset, now, [])
            if result and not result["stale"]:
                annual = [r for r in filings if r.report == "annual"]
                if annual:
                    add(
                        "Fundamental Analysis",
                        "Profit growth %",
                        result["metrics"].get("profit_growth"),
                        annual[-1].published_at,
                        [r.url for r in annual[-3:]],
                        400,
                    )
                break
    if rows:
        source, at, _ = max(rows, key=lambda r: r[1])
        prices = dict(
            sorted(
                [(t, v) for s, t, v in rows if s == source], key=lambda pair: pair[0]
            )
        )
        add("Market Data", "Latest close", prices[at], at, [source], 4)
        if len(prices) >= 20:
            add(
                "Technical Analysis",
                "Distance to 20-close mean %",
                100 * (prices[at] / mean(list(prices.values())[-20:]) - 1),
                at,
                [source],
                4,
            )
    global_rows, _ = read_inputs(conn, now)
    for name, keys in [
        ("Macroeconomic", ("REPO", "ININF", "REAL10Y", "DXY", "US10Y", "USD/INR")),
        ("Institutional Activity", ("FII", "DII")),
        ("Commodity Intelligence", ("BRENT", "WTI", "GOLD", "SILVER")),
    ]:
        eligible = [
            (p, k) for k in keys for p in global_rows.get(k, []) if valid(k, p, now)
        ]
        if eligible:
            point, key = max(eligible, key=lambda z: (z[0].observed, z[0].known))
            add(
                name,
                key + " · " + CAT[key][2],
                point.value,
                point.observed,
                [point.source],
                CAT[key][4],
            )
    _, events, news = inputs(conn, now)
    active = latest([e for e in events if e["reliability"] >= 0.6], now)
    if active:
        add(
            "Geopolitical",
            "Risk index",
            risk(active, now),
            active[0]["at"],
            [e["source"] + f" · event {e['id']}" for e in active[:4]],
            7,
        )
    reliable = sorted(
        [
            r
            for r in news
            if r.published_at
            and r.published_at <= r.available_at
            and r.ingested_at <= now
            and r.intelligence.get("source_reliability", 0) >= 0.6
        ],
        key=lambda r: r.observed_at,
        reverse=True,
    )
    if reliable:
        add(
            "News Sentiment",
            "Market sentiment",
            aggregate(reliable, now),
            reliable[0].observed_at,
            [r.url for r in reliable[:4]],
            3,
        )
    return items
