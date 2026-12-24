"""Read-only NSE tape and validation bridge. Never accepts a user price as a fill."""

from datetime import datetime, time, timedelta

from sqlalchemy import select

from . import decision_api
from . import models as m
from .forecast_api import ASSETS
from .global_data import IST
from .market import holidays, session_status
from .paper import Ticket, message, process, submit, summary


def universe(conn):
    return {
        a.id: a
        for a in conn.scalars(
            select(m.Asset)
            .join(m.Exchange)
            .where(
                m.Exchange.code == "NSE",
                m.Asset.kind == "equity",
                m.Asset.currency == "INR",
            )
        )
    }


def available(t, at):
    return (
        t.observed_at <= at,
        t.published_at <= at,
        t.available_at <= at,
        t.ingested_at <= at,
    )


def daily(conn, source, key, at):
    t = m.HistoricalPrice
    rows = conn.scalars(
        select(t)
        .where(
            t.asset_id == int(key),
            t.source == source,
            t.timeframe == "1d",
            *available(t, at),
        )
        .order_by(t.observed_at.desc(), t.available_at.desc(), t.id.desc())
        .limit(150)
    )
    result = {}
    for r in rows:
        day = r.observed_at.astimezone(IST).date()
        if day.weekday() < 5 and day not in holidays("NSE"):
            result.setdefault(day.isoformat(), float(r.close))
    return result


def sector(conn, key, at):
    d = m.Disclosure
    return (
        conn.scalar(
            select(d.sector)
            .where(d.asset_id == int(key), *available(d, at))
            .order_by(d.available_at.desc())
            .limit(1)
        )
        or "Unclassified"
    )


def benchmark(conn, b, at):
    idx = conn.scalar(
        select(m.Asset.id)
        .join(m.Exchange)
        .where(
            m.Exchange.code == "NSE",
            m.Asset.symbol.in_(["NIFTY", "NIFTY 50", "NIFTY50"]),
            m.Asset.kind == "index",
        )
        .order_by(m.Asset.id)
    )
    if not idx:
        return None
    history = daily(conn, b["source"], idx, at)
    if not history:
        return None
    price = history[max(history)]
    if "base" not in b:
        b["base"] = price
        b["base_date"] = max(history)
        b["base_equity"] = summary(b)["equity"]
    return 100 * (price / b["base"] - 1)


def snapshot(conn, b, at):
    s = summary(b)
    day = at.astimezone(IST).date().isoformat()
    point = {
        "day": day,
        "equity": s["equity"],
        "benchmark": benchmark(conn, b, at),
        "performance": s["performance"],
        "at": at.isoformat(),
    }
    point["comparable"] = (
        100 * (s["equity"] / b["base_equity"] - 1) if b.get("base_equity") else None
    )
    if b["curve"] and day == b["curve"][-1]["day"]:
        b["curve"][-1] = point
    else:
        b["curve"].append(point)


def watch(b, key, bar):
    for rule in b["rules"]:
        if (
            str(rule["asset"]) != key
            or datetime.fromisoformat(rule["created"]) >= bar["start"]
        ):
            continue
        values = rule["values"]
        price = bar["close"]
        kind = rule["kind"]
        level = rule["level"]
        if values:
            prev = values[-1]
            if (
                kind == "Movement"
                and abs(100 * (price / prev - 1)) >= level
                or kind == "Breakout"
                and len(values) == 20
                and price > max(values)
                or kind == "Support"
                and prev >= level > price
                or kind == "Resistance"
                and prev <= level < price
            ):
                message(
                    b,
                    kind,
                    f"{rule['symbol']} · {prev:.2f} → {price:.2f} INR · {b['source']}",
                    bar["known"],
                )
        rule["values"] = (values + [price])[-20:]


def sync(conn, b, now):
    keys = (
        set(b["positions"])
        | {str(o["asset"]) for o in b["orders"] if o["status"] == "open"}
        | {str(r["asset"]) for r in b["rules"]}
    )
    intraday = b["frame"] == "1m"
    t = m.IntradayCandle if intraday else m.HistoricalPrice
    tape = []
    for key in keys:
        last = datetime.fromisoformat(b["cursors"].get(key, b["created"]))
        rows = conn.scalars(
            select(t)
            .where(
                t.asset_id == int(key),
                t.source == b["source"],
                t.timeframe == b["frame"],
                t.observed_at > last,
                *available(t, now),
            )
            .order_by(t.observed_at, t.available_at, t.id)
            .limit(2500)
        )
        for r in rows:
            end = r.observed_at.astimezone(IST)
            start = (
                end - timedelta(minutes=1)
                if intraday
                else end.replace(hour=9, minute=15, second=0, microsecond=0)
            )
            if (
                session_status("NSE", start) != "scheduled open"
                or end.time() > time(15, 30)
                or (not intraday and end.time() != time(15, 30))
            ):
                continue
            known = max(r.available_at, r.ingested_at, r.published_at, end)
            tape.append(
                (
                    known,
                    end,
                    key,
                    r.id,
                    {
                        "start": start,
                        "end": end,
                        "known": known,
                        "volume": float(r.volume or 0),
                        "open": float(r.open),
                        "close": float(r.close),
                        "low": float(r.low),
                        "high": float(r.high),
                    },
                )
            )
    for known, end, key, _, bar in sorted(tape):
        if end <= datetime.fromisoformat(b["cursors"].get(key, b["created"])):
            continue
        b["cursors"][key] = end.isoformat()
        watch(b, key, bar)
        histories = {}
        group = "Unclassified"
        if any(
            o["status"] == "open" and o["side"] == "buy" and str(o["asset"]) == key
            for o in b["orders"]
        ):
            histories = {
                k: daily(conn, b["source"], k, bar["start"])
                for k in set(b["positions"]) | {key}
            }
            group = sector(conn, key, bar["start"])
        process(b, key, bar, histories, group)
    if tape:
        snapshot(conn, b, now)


def auto(conn, b, assets, now):
    c = b["controls"]
    asset = assets.get(c["automation"])
    if not asset or c["suspended"] or b["blocked"] or asset.symbol not in ASSETS:
        return
    if str(asset.id) in b["positions"] or any(
        o["asset"] == asset.id and o["status"] == "open" for o in b["orders"]
    ):
        return
    h = c["horizon"]
    v = m.ModelVersion
    row = conn.scalar(
        select(v)
        .where(
            v.source == "tv12",
            v.name == f"replay/{asset.symbol}/{h}",
            *available(v, now),
        )
        .order_by(v.observed_at.desc(), v.id.desc())
        .limit(1)
    )
    if not row or row.id in b["used"]:
        return
    info = row.metrics["summary"]
    if info.get("status") != "Validated" or info.get("source") != b["source"]:
        return
    result = decision_api.research(conn, asset.symbol, h)
    setup = result["setup"]
    if (
        not setup
        or result["version"] != row.version
        or not result["fresh"]
        or result["classification"] not in ("Strong bullish", "Bullish")
    ):
        return
    origin = datetime.fromisoformat(
        row.metrics.get("evidence", {}).get("observed", row.observed_at.isoformat())
    )
    expires = decision_api.end_of_horizon(asset.symbol, origin, h)
    when = max(now, result["as_of"], row.published_at)
    if when >= expires:
        return
    entry = max(setup["entry"])
    target = min(setup["exit"])
    if not 0 < setup["stop"] < entry < target:
        return
    t = Ticket(
        asset=asset.id,
        kind="limit",
        side="buy",
        price=entry,
        stop=setup["stop"],
        target=target,
        qty=10000000,
        note="Validated frozen replay · auto-size at fill",
    )
    submit(
        b,
        t,
        asset.symbol,
        when,
        version=row.version,
        predicted=row.published_at.isoformat(),
        valid_until=decision_api.end_of_horizon(asset.symbol, origin, 1).isoformat(),
        expires=expires.isoformat(),
    )
    b["used"].append(row.id)
    message(
        b,
        "AI paper order",
        asset.symbol + " · validated setup queued · " + row.version,
        when,
    )
