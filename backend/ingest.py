"""Run as python -m backend.ingest. No outbound calls on app startup."""

import argparse
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from . import models as m
from .feeds import CSVFeed, Kite, Product, Provider, reference_rates
from .storage import db


def ensure(s, model, keys, values, source):
    record = s.scalar(select(model).filter_by(**keys))
    if not record:
        record = model(**keys, **values, **m.local(source))
        s.add(record)
        s.flush()
    elif any(getattr(record, k) != v for k, v in values.items()):
        raise ValueError("Conflicting reference data for " + str(keys))
    return record


def lock(s, key):
    s.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": key})


def provider(s, name, mode, needs):
    return ensure(
        s, m.Provider, {"name": name}, {"mode": mode, "requires_key": needs}, name
    )


def sync(s, feed: Provider, p: Product, start: date, end: date, incremental=True):
    if end < start:
        raise ValueError("Invalid dates")
    lock(s, "market-import")
    provider(s, feed.name, feed.mode, feed.requires_key)
    ex = ensure(
        s,
        m.Exchange,
        {"code": p.exchange},
        {"name": p.exchange, "timezone": p.timezone},
        feed.name,
    )
    asset = ensure(
        s,
        m.Asset,
        {"symbol": p.symbol, "exchange_id": ex.id},
        {"name": p.symbol, "kind": p.kind, "currency": p.currency},
        feed.name,
    )
    model = m.HistoricalPrice if p.timeframe == "1d" else m.IntradayCandle
    base = select(model).filter_by(
        asset_id=asset.id, source=feed.name, timeframe=p.timeframe
    )
    zone = ZoneInfo(p.timezone)
    if incremental:
        last = s.scalar(base.with_only_columns(func.max(model.observed_at)))
        if last and last.astimezone(zone).date() <= end:
            start = max(start, last.astimezone(zone).date() - timedelta(days=5))
    bars = feed.history(p, start, end)
    if not bars:
        raise ValueError("No complete bars in range")
    versions = {
        (r.observed_at, r.available_at): r
        for r in s.scalars(
            base.where(model.observed_at >= min(b.observed_at for b in bars)).order_by(
                model.available_at
            )
        )
    }
    existing = {r.observed_at: r for r in versions.values()}
    count = 0
    for bar in sorted(bars, key=lambda b: b.available_at):
        old = versions.get((bar.observed_at, bar.available_at)) or existing.get(
            bar.observed_at
        )
        if old:
            if all(
                getattr(old, k) == getattr(bar, k)
                for k in ("open", "high", "low", "close", "volume", "adjusted_close")
            ):
                continue
            if bar.available_at <= old.available_at:
                raise ValueError("Conflicting or out-of-order revision")
        record = model(
            asset_id=asset.id,
            source=feed.name,
            timeframe=p.timeframe,
            **bar.model_dump(),
        )
        versions[bar.observed_at, bar.available_at] = record
        existing[bar.observed_at] = record
        s.add(record)
        count += 1
    for action in feed.actions(p):
        keys = {k: action[k] for k in ("kind", "effective_at", "available_at")}
        keys.update(asset_id=asset.id, source=feed.name)
        old = s.scalar(select(m.CorporateAction).filter_by(**keys))
        if not old:
            s.add(m.CorporateAction(asset_id=asset.id, source=feed.name, **action))
        elif old.amount != action["amount"]:
            raise ValueError("Conflicting action")
    s.flush()
    return {
        "asset_id": asset.id,
        "received": len(bars),
        "inserted": count,
        "source": feed.name,
    }


def rates(s, name, start, end, incremental=True):
    lock(s, "market-import")
    provider(s, name, "eod", False)
    model = m.EconomicIndicator
    base = select(model).where(model.source == name)
    if incremental:
        last = s.scalar(base.with_only_columns(func.max(model.observed_at)))
        if last and last.date() <= end:
            start = max(start, last.date() - timedelta(days=5))
    old = {
        (r.series, r.observed_at.date()): r.value
        for r in s.scalars(base.order_by(model.available_at))
    }
    count = received = 0
    for day, series, value, unit, country in reference_rates(name, start, end):
        if day < start or day > end or day > m.now().date() or not value.is_finite():
            raise ValueError("Invalid dated observation")
        received += 1
        if old.get((series, day)) == value:
            continue
        old[series, day] = value
        stamp = m.local(name)
        stamp["observed_at"] = datetime.combine(day, datetime.min.time(), tzinfo=UTC)
        s.add(model(series=series, value=value, unit=unit, country=country, **stamp))
        count += 1
    if not received:
        raise ValueError("No observations")
    return {"received": received, "inserted": count, "source": name}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("feed", choices=["csv", "kite", "frankfurter", "treasury"])
    a.add_argument(
        "--start",
        type=date.fromisoformat,
        default=m.now().date() - timedelta(days=365 * 15),
    )
    a.add_argument("--end", type=date.fromisoformat, default=m.now().date())
    a.add_argument("--full", action="store_true")
    a.add_argument("--file", type=Path)
    a.add_argument("--actions", type=Path)
    a.add_argument("--source")
    a.add_argument("--fallback-file", type=Path)
    a.add_argument("--token", type=int)
    a.add_argument("--mode", default="eod")
    a.add_argument("--symbol")
    a.add_argument("--kind", default="equity")
    a.add_argument("--exchange", default="NSE")
    a.add_argument("--currency", default="INR")
    a.add_argument("--timezone", default="Asia/Kolkata")
    a.add_argument("--timeframe", default="1d")
    args = a.parse_args()
    if args.end < args.start:
        a.error("End precedes start")
    with Session(db) as s:
        if args.feed in ("frankfurter", "treasury"):
            result = rates(s, args.feed, args.start, args.end, not args.full)
        else:
            if not args.symbol:
                a.error("Set --symbol")
            p = Product.model_validate(
                {k: getattr(args, k) for k in Product.model_fields}
            )
            if args.feed == "csv":
                if not args.file or not args.source:
                    a.error("Supply --file and --source")
                feed = CSVFeed(args.file, args.source, args.mode, args.actions)
            else:
                if not args.token:
                    a.error("Set broker instrument --token")
                feed = Kite(args.token)
            try:
                result = sync(s, feed, p, args.start, args.end, not args.full)
            except httpx.HTTPError:
                if not args.fallback_file or not args.source:
                    raise
                s.rollback()
                result = sync(
                    s,
                    CSVFeed(args.fallback_file, args.source, args.mode, args.actions),
                    p,
                    args.start,
                    args.end,
                    not args.full,
                )
        s.commit()
        print(result)


if __name__ == "__main__":
    main()
