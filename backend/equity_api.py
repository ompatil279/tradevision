"""Historical screening based on issuer availability, with explicit coverage."""

from collections import defaultdict
from datetime import timedelta
from math import isfinite
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime
from sqlalchemy import select

from . import models as m
from .auth import DB
from .fundamentals import PRESETS, assess, company, dated
from .geo_api import cutoff
from .global_data import IST

router = APIRouter(prefix="/equities", tags=["Equity research"])
Scope = Literal["preferred", "standalone", "consolidated"]
METRICS = [
    "revenue",
    "profit",
    "eps",
    "revenue_growth",
    "profit_growth",
    "pe",
    "pb",
    "roe",
    "roce",
    "debt_equity",
    "operating_margin",
    "fcf",
    "dividend_yield",
    "promoter",
    "pledged",
    "institutional",
    "holding_change",
    "quarter_eps",
    "expected_eps",
    "surprise",
    "revenue_qoq",
    "profit_qoq",
    "revenue_yoy",
    "profit_yoy",
    "profitable_years",
    "price",
    "momentum",
    "rsi",
    "distance_to_high",
    "car",
    "gnpa",
    "nnpa",
    "nim",
    "roa",
    "casa",
    "cost_income",
    "loans",
]


def known(t, at):
    return t.observed_at <= at, t.published_at <= at, t.available_at <= at


def universe(conn, at, scope):
    d = m.Disclosure
    grouped = defaultdict(lambda: defaultdict(list))
    names = {}
    for row, symbol, exchange in conn.execute(
        select(d, m.Asset.symbol, m.Exchange.code)
        .join(m.Asset, d.asset_id == m.Asset.id)
        .join(m.Exchange, m.Asset.exchange_id == m.Exchange.id)
        .where(*known(d, at))
        .order_by(d.available_at, d.id)
    ):
        names[row.asset_id] = (exchange, symbol)
        grouped[row.asset_id][row.scope].append(row)
    prices = defaultdict(lambda: defaultdict(dict))
    splits = defaultdict(list)
    t = m.HistoricalPrice
    for row in conn.scalars(
        select(t)
        .join(m.Provider, m.Provider.name == t.source)
        .where(
            *known(t, at),
            m.Provider.mode != "simulated",
            t.timeframe == "1d",
            t.asset_id.in_(list(grouped)),
            t.observed_at >= at - timedelta(days=365),
        )
        .order_by(t.available_at, t.id)
    ):
        prices[row.asset_id][row.source][row.observed_at.astimezone(IST).date()] = row
    a = m.CorporateAction
    for r in conn.scalars(
        select(a)
        .join(m.Provider, m.Provider.name == a.source)
        .where(
            *known(a, at),
            a.kind == "split",
            m.Provider.mode != "simulated",
            a.effective_at <= at,
        )
    ):
        splits[r.asset_id].append(r.effective_at.astimezone(IST).date())
    result = {}
    for key, scopes in grouped.items():
        sources = prices[key]
        bars = []
        if sources:
            provider = max(sources, key=lambda s: (max(sources[s]), len(sources[s]), s))
            bars = sorted(sources[provider].values(), key=lambda b: b.observed_at)[
                -250:
            ]
        for choice in (
            ["consolidated", "standalone"] if scope == "preferred" else [scope]
        ):
            rows = scopes.get(choice, [])
            item = company(rows, bars, *names[key], at, splits[key])
            if item:
                result[key] = (item, rows)
                break
    cohorts = defaultdict(list)
    for x, _ in result.values():
        cohorts[x["sector"], x["type"], x["scope"], x["fy"]].append(x)
    for x, _ in result.values():
        peers = [
            p
            for p in cohorts[x["sector"], x["type"], x["scope"], x["fy"]]
            if p["id"] != x["id"] and x["fy"]
        ]
        x["peer_ids"] = [p["id"] for p in peers]
        assess(x, peers, at)
    return result


def matches(condition):
    try:
        key, op, raw = condition.split(":")
        n = float(raw)
        if key not in METRICS or op not in ("min", "max") or not isfinite(n):
            raise ValueError
    except ValueError as exc:
        raise HTTPException(422, "Use metric:min:number or metric:max:number") from exc

    def check(x):
        v = x["metrics"].get(key)
        return v is not None and (v >= n if op == "min" else v <= n)

    return check


@router.get("/screen")
def screen(
    conn: DB,
    as_of: AwareDatetime | None = None,
    scope: Scope = "preferred",
    q: str = "",
    sector: str = "",
    preset: str = "",
    rule: Annotated[list[str] | None, Query()] = None,
    sort: str = "symbol",
    descending: bool = False,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    if (preset and preset not in PRESETS) or sort not in ["symbol", *METRICS]:
        raise HTTPException(422, "Unknown screen or ordering")
    tests = [matches(r) for r in (rule or [])]
    at = cutoff(as_of)
    items = [x for x, _ in universe(conn, at, scope).values()]
    filtered = [
        x
        for x in items
        if q.casefold() in (x["symbol"] + " " + x["name"]).casefold()
        and (not sector or sector == x["sector"])
        and (not preset or preset in x["screens"])
        and all(test(x) for test in tests)
    ]
    filtered.sort(
        key=lambda x: (x["symbol"], x["exchange"]),
        reverse=descending and sort == "symbol",
    )
    if sort != "symbol":
        filtered.sort(
            key=lambda x: (
                x["metrics"].get(sort) is None,
                (x["metrics"].get(sort) or 0) * (-1 if descending else 1),
            )
        )
    return {
        "at": at,
        "universe": len(items),
        "count": len(filtered),
        "items": filtered[offset : offset + limit],
        "presets": PRESETS,
        "metrics": METRICS,
        "sectors": sorted({x["sector"] for x in items}),
    }


@router.get("/{asset_id}")
def detail(
    asset_id: int,
    conn: DB,
    as_of: AwareDatetime | None = None,
    scope: Scope = "preferred",
):
    at = cutoff(as_of)
    result = universe(conn, at, scope)
    if asset_id not in result:
        raise HTTPException(404, "No published statement at this cutoff and scope")
    x, rows = result[asset_id]
    a = m.Article
    news = []
    names = {x["symbol"].casefold(), x["name"].casefold()}
    for r in conn.scalars(
        select(a)
        .where(
            a.available_at <= at,
            a.ingested_at <= at,
            a.observed_at <= at,
            (a.published_at <= at) | a.published_at.is_(None),
            a.intelligence.is_not(None),
        )
        .order_by(a.observed_at.desc())
        .execution_options(yield_per=200)
    ):
        if any(c.casefold() in names for c in r.intelligence.get("companies", [])):
            news.append(
                {
                    "title": r.title,
                    "url": r.url,
                    "source": r.source,
                    "at": r.observed_at,
                }
            )
            if len(news) == 10:
                break
    current = {r.id for group in dated(rows).values() for r in group.values()}
    history = [
        {
            "report": r.report,
            "period": r.period_end,
            "source": r.source,
            "url": r.url,
            "published": r.published_at,
            "available": r.available_at,
            "facts": r.facts,
            "latest": r.id in current,
        }
        for r in reversed(rows)
    ]
    return {
        "at": at,
        "company": x,
        "peers": [result[i][0] for i in x["peer_ids"]],
        "history": history,
        "news": news,
    }
