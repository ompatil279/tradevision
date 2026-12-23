"""Point-in-time joins with independent session and knowledge clocks."""

from collections import defaultdict
from datetime import UTC, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import select

from backend import models as m
from backend.fundamentals import company
from backend.geo_api import latest, risk
from backend.global_api import read_inputs
from backend.global_data import CAT, IST
from backend.global_engine import replay, valid
from backend.market import holidays
from backend.metal_api import defaults, inputs
from backend.metal_data import spot_closes
from backend.metal_engine import BUILD, Tape, spec
from backend.news import aggregate

from .engine import Insufficient


def prices(conn, asset, at, source):
    groups = defaultdict(dict)
    metals = asset in BUILD
    zone = UTC if metals else IST
    closed = holidays("METALS" if metals else "NSE")
    filings = []
    if metals:
        rows = (r for r in spot_closes(conn, at) if r.series == asset + "_SPOT")
    else:
        ids = conn.scalars(
            select(m.Asset.id)
            .join(m.Exchange)
            .where(
                m.Exchange.code == "NSE",
                m.Asset.symbol.in_([asset, asset.replace(" ", "")]),
            )
        ).all()
        t = m.HistoricalPrice
        rows = conn.scalars(
            select(t)
            .join(m.Provider, m.Provider.name == t.source)
            .where(
                t.asset_id.in_(ids),
                t.timeframe == "1d",
                m.Provider.mode.in_(["eod", "live", "delayed"]),
                t.available_at <= at,
            )
            .order_by(t.available_at, t.id)
        )
        d = m.Disclosure
        filings = list(
            conn.scalars(
                select(d)
                .where(d.asset_id.in_(ids), d.available_at <= at)
                .order_by(d.available_at, d.id)
            )
        )
        a = m.CorporateAction
        splits = {
            r.effective_at.astimezone(zone).date()
            for r in conn.scalars(
                select(a)
                .join(m.Provider, m.Provider.name == a.source)
                .where(
                    a.asset_id.in_(ids),
                    a.kind.in_(["split", "bonus"]),
                    a.available_at <= at,
                    m.Provider.mode != "simulated",
                )
            )
        }
    for r in rows:
        when = max(r.observed_at, r.available_at, r.published_at)
        day = r.observed_at.astimezone(zone).date()
        if (
            when > at
            or when - r.observed_at > timedelta(hours=12)
            or day in closed
            or day.weekday() > 4
        ):
            continue
        name = f"{r.source} · {r.instrument}" if metals else r.source
        if source and source != name:
            continue
        if not metals and day in splits:
            continue
        price = float(r.value if metals else r.close)
        if price > 0:
            groups[name].setdefault(day, (when, r.observed_at, price))
    if not groups:
        raise Insufficient("No eligible daily closes for this feed")
    provider = min(groups, key=lambda s: (min(groups[s].values())[0], s))
    daily = groups[provider]
    dates = pd.bdate_range(min(daily), max(daily), freq="C", holidays=list(closed)).date
    frame = pd.DataFrame(
        [daily.get(d, (pd.NaT, pd.NaT, np.nan)) for d in dates],
        columns=["known", "observed", "price"],
    )
    frame.index = pd.DatetimeIndex(frame.known)
    known = frame.index.dropna()
    if not known.is_monotonic_increasing or not known.is_unique:
        raise Insufficient("Daily closes have conflicting availability times")
    frame["session"] = np.arange(len(frame))
    return frame, provider, filings


def context(conn, at, asset, times, filings, provenance=None):
    signals = {}
    for key, sources in sorted(read_inputs(conn, at, grouped=True).items()):
        rows = min(
            sources.values(), key=lambda r: (min(p.known for p in r), r[0].source)
        )
        readings = replay(key, rows, times)
        if provenance is not None:
            point = readings[-1][0]
            if valid(key, point, times[-1]):
                for prefix in ("level_", "change_"):
                    provenance[prefix + key] = {
                        "sources": [point.source + " · " + key],
                        "at": point.observed.isoformat(),
                        "days": CAT[key][4],
                    }
        signals["level_" + key] = [
            p.value if valid(key, p, t) else None
            for (p, _, _), t in zip(readings, times)
        ]
        signals["change_" + key] = [v for _, _, v in readings]
    groups, events, articles = inputs(conn, at, True)
    articles = [
        a for a in articles if a.published_at is not None and a.published_at <= at
    ]
    for event in events:
        event["available"] = max(event["at"], event["available"], event["published"])
    if provenance is not None:
        articles = [
            a
            for a in articles
            if a.intelligence.get("source_reliability", 0) >= 0.6
            and a.published_at <= a.available_at
        ]
        events = [e for e in events if e["reliability"] >= 0.6]
    tape = Tape(defaults(groups), events, articles)
    extra = []
    for t in times:
        recent = [
            a
            for a in articles
            if t - timedelta(days=7) < a.observed_at <= t
            and max(a.ingested_at, a.published_at, a.available_at) <= t
        ]
        if provenance is not None and t == times[-1]:
            for field, subset in [
                ("market_sentiment", recent),
                (
                    "issuer_sentiment",
                    [a for a in recent if asset in a.intelligence["assets"]],
                ),
            ]:
                if subset:
                    ordered = sorted(subset, key=lambda a: a.observed_at, reverse=True)
                    provenance[field] = {
                        "sources": [a.url for a in ordered[:4]],
                        "at": ordered[0].observed_at.isoformat(),
                        "days": 3,
                    }
            active = latest(events, t)
            if active:
                provenance["geo_risk"] = {
                    "sources": [f"{e['source']} · event {e['id']}" for e in active[:4]],
                    "at": active[0]["at"].isoformat(),
                    "days": 7,
                }
        item = {
            "news_events": len({a.cluster_id for a in recent}),
            "market_sentiment": aggregate(recent, t),
            "geo_risk": risk(latest(events, t), t),
        }
        item["elections"] = sum(e["category"] == "Election" for e in latest(events, t))
        mentions = [a for a in recent if asset in a.intelligence["assets"]]
        item["issuer_sentiment"] = aggregate(mentions, t, asset)
        if asset in BUILD:
            tape.advance(t)
            if provenance is not None and t == times[-1]:
                for k in (
                    "SOLAR",
                    "ETF_FLOW",
                    "INVENTORY",
                    "DEMAND",
                    "SUPPLY",
                    "CENTRAL_BANK",
                    "PHYSICAL",
                    "MINING",
                ):
                    if point := tape.get(k):
                        provenance["metal_" + k] = {
                            "sources": [point.source + " · " + k],
                            "at": point.observed.isoformat(),
                            "days": spec(k)[2],
                        }
            item.update(
                {
                    "metal_" + k: v
                    for k, v in BUILD[asset](tape).items()
                    if isinstance(v, (float, int))
                }
            )
        if filings:
            for scope in ("consolidated", "standalone"):
                known = [
                    r
                    for r in filings
                    if r.scope == scope
                    and max(r.observed_at, r.available_at, r.published_at) <= t
                ]
                result = company(known, [], "NSE", asset, t, [])
                if result:
                    if (
                        provenance is not None
                        and t == times[-1]
                        and not result["stale"]
                    ):
                        annual = sorted(
                            [r for r in known if r.report == "annual"],
                            key=lambda r: r.period_end,
                            reverse=True,
                        )
                        if annual:
                            for k in ("profit_growth", "revenue_growth", "roe"):
                                provenance["issuer_" + k] = {
                                    "sources": [r.url for r in annual[:3]],
                                    "at": annual[0].published_at.isoformat(),
                                    "days": 400,
                                }
                    item.update(
                        {
                            "issuer_" + k: v
                            for k, v in result["metrics"].items()
                            if isinstance(v, (float, int))
                        }
                    )
                    break
        extra.append(item)
    return pd.concat(
        [pd.DataFrame(signals, index=times), pd.DataFrame(extra, index=times)], axis=1
    )


def dataset(raw, h, external=None):
    p = raw.price
    r = np.log(p).diff() * 100
    sigma = r.rolling(20).std()
    gain = r.clip(lower=0).rolling(14).mean()
    scale = r.abs().rolling(14).mean()
    month = raw.observed.dt.month * 2 * np.pi / 12
    x = pd.DataFrame(
        {
            "daily": r,
            "sigma": sigma,
            "rsi": 100 * gain / scale,
            "trend": p / p.rolling(20).mean() - 1,
            "regime": np.sign(p.diff(20))
            * (sigma > sigma.rolling(20).mean()).astype(float),
            "month_sin": np.sin(month),
            "month_cos": np.cos(month),
            "weekday": raw.observed.dt.weekday,
        }
    )
    for n in (3, 5, 10, 20):
        x[f"return_{n}"] = p.pct_change(n, fill_method=None) * 100
    fields = list(x)
    x["price"] = p
    x["session"] = raw.session
    x["momentum"] = p.pct_change(h, fill_method=None) * 100
    x["band"] = np.maximum(0.20, 0.5 * sigma * np.sqrt(h))
    x["realized"] = r.pow(2).rolling(h).sum().shift(-h) ** 0.5
    x["target"] = (p.shift(-h) / p - 1) * 100
    x["end"] = raw.known.shift(-h).where(x.realized.notna())
    x = x.dropna(subset=["sigma", "momentum"])
    if x.empty or x.index[-1] != raw.index[-1]:
        raise Insufficient("Incomplete recent session history")
    if external is not None:
        other = external(x.index)
        x = x.join(other)
        fields.extend(other.columns)
    return x.replace([np.inf, -np.inf], np.nan), fields
