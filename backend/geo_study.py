"""Point-in-time event windows, matching benchmarks and uncertainty estimates."""

from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise
from zoneinfo import ZoneInfo

import numpy as np
from sqlalchemy import select

from . import models as m
from .market import holidays
from .metal_data import spot_closes

HORIZONS = (1, 3, 7, 30, 90)
BASE = ("NIFTY", "BANK NIFTY", "SENSEX", "GOLD", "SILVER", "BRENT", "USD/INR")
SECTOR = {
    "Energy": "NIFTY ENERGY",
    "Banking": "BANK NIFTY",
    "Technology": "NIFTY IT",
    "Auto": "NIFTY AUTO",
    "Metals": "NIFTY METAL",
    "Healthcare": "NIFTY HEALTHCARE",
    "Transport": "NIFTY TRANSPORTATION & LOGISTICS",
    "Infrastructure": "NIFTY INFRA",
    "Defence": "NIFTY INDIA DEFENCE",
    "Insurance": "NIFTY FINANCIAL SERVICES",
    "Financial services": "NIFTY FINANCIAL SERVICES",
}
ALIASES = {
    "NIFTY 50": "NIFTY",
    "NIFTY50": "NIFTY",
    "NIFTY BANK": "BANK NIFTY",
    "BANKNIFTY": "BANK NIFTY",
    "NIFTY500": "NIFTY 500",
    "BSE SENSEX": "SENSEX",
    "USDINR": "USD/INR",
    "BRENT CRUDE": "BRENT",
}


@dataclass(frozen=True)
class Close:
    at: datetime
    known: datetime
    value: float


@dataclass
class Series:
    source: str
    exchange: str
    zone: str
    rows: list[Close]


def prices(conn, cutoff, keys):
    groups = defaultdict(dict)
    t = m.HistoricalPrice
    g = m.GlobalObservation

    def eligible(table):
        return (
            table.observed_at < cutoff,
            table.available_at < cutoff,
            table.published_at < cutoff,
        )

    def add(key, source, exchange, zone, row, value):
        if value <= 0:
            return
        point = Close(row.observed_at, row.available_at, float(value))
        series = groups[key, source, exchange, zone]
        day = point.at.astimezone(ZoneInfo(zone)).date()
        if day not in series or point.known < series[day].known:
            series[day] = point

    stmt = (
        select(
            t, m.Asset.symbol, m.Asset.currency, m.Exchange.code, m.Exchange.timezone
        )
        .join(m.Asset, t.asset_id == m.Asset.id)
        .join(m.Exchange, m.Asset.exchange_id == m.Exchange.id)
        .join(m.Provider, t.source == m.Provider.name)
        .where(
            *eligible(t),
            t.timeframe == "1d",
            m.Provider.mode != "simulated",
            m.Asset.kind != "future",
            m.Asset.symbol.in_(keys | set(ALIASES)),
        )
    )
    for row, symbol, currency, code, zone in conn.execute(stmt):
        key = ALIASES.get(symbol, symbol)
        if key in keys:
            add(
                key, f"{row.source} · {symbol} · {currency}", code, zone, row, row.close
            )
    for row in conn.scalars(
        select(g).where(
            *eligible(g), g.series.in_(keys), g.timing == "exact", g.value.is_not(None)
        )
    ):
        exchange = "NSE" if row.series == "NIFTY" else row.series
        add(
            row.series,
            f"{row.source} · {row.unit}",
            exchange,
            "Asia/Kolkata" if exchange == "NSE" else "UTC",
            row,
            row.value,
        )
    if keys & {"GOLD", "SILVER"}:
        for r in spot_closes(conn, cutoff):
            key = r.series.removesuffix("_SPOT")
            if key in keys and r.available_at < cutoff:
                add(
                    key,
                    " · ".join(filter(None, (r.source, r.instrument, r.unit))),
                    "METALS",
                    "UTC",
                    r,
                    r.value,
                )
    result = {}
    for (key, source, exchange, zone), days in sorted(groups.items()):
        if key not in result or len(days) > len(result[key].rows):
            result[key] = Series(
                source, exchange, zone, [days[d] for d in sorted(days)]
            )
    return result


def contiguous(rows, zone, closures):
    local = ZoneInfo(zone)
    for a, b in pairwise(rows):
        day = a.at.astimezone(local).date() + timedelta(days=1)
        end = b.at.astimezone(local).date()
        if (end - day).days > 7:
            return False
        while day < end:
            if day.weekday() < 5 and day not in closures:
                return False
            day += timedelta(days=1)
    return True


def move(a, b):
    return 100 * (b.value / a.value - 1)


def window(series, at, h, benchmark=None):
    rows = series.rows
    i = bisect_left(rows, at, key=lambda p: p.at)
    if i == 0 or i + h > len(rows):
        return None
    left, right = rows[i - 1], rows[i + h - 1]
    if left.known >= at or not contiguous(
        rows[i - 1 : i + h], series.zone, holidays(series.exchange)
    ):
        return None
    reference = None
    if benchmark is not None:
        ref = benchmark.rows
        start = bisect_left(ref, left.at, key=lambda p: p.at)
        if (
            start + h < len(ref)
            and ref[start].at == left.at
            and ref[start].known < at
            and all(ref[start + j].at == rows[i - 1 + j].at for j in range(1, h + 1))
        ):
            reference = move(ref[start], ref[start + h])
    elif i >= 61:
        prior = rows[i - 61 : i]
        if all(p.known < at for p in prior) and contiguous(
            prior, series.zone, holidays(series.exchange)
        ):
            reference = 100 * ((left.value / prior[0].value) ** (h / 60) - 1)
    return {
        "start": left.at,
        "end": right.at,
        "raw": move(left, right),
        "benchmark": reference,
        "excess": move(left, right) - reference if reference is not None else None,
    }


def stats(sample):
    n = len(sample)
    if not n:
        return {"n": 0, "median": None, "iqr": None, "ci": None}
    values = np.array(sample)
    low, mid, high = np.percentile(values, [25, 50, 75])
    ci = None
    if n >= 5:
        resampled = np.random.default_rng(812).choice(values, (2000, n))
        ci = np.percentile(np.median(resampled, axis=1), [2.5, 97.5]).round(4).tolist()
    return {
        "n": n,
        "median": round(float(mid), 4),
        "iqr": round(float(high - low), 4) if n > 1 else None,
        "ci": ci,
    }


def study(keys, history, series):
    matrix = []
    for key in keys:
        data = series.get(key)
        ref = (
            "NIFTY 500"
            if key == "NIFTY"
            else "60-session drift"
            if key in {"GOLD", "SILVER", "BRENT", "WTI", "USD/INR"}
            else "NIFTY"
        )
        cells = {}
        for h in HORIZONS:
            results = []
            overlap = 0
            for event in history:
                if not data:
                    break
                if ref == "60-session drift":
                    result = window(data, event["at"], h)
                else:
                    result = window(
                        data, event["at"], h, series.get(ref, Series("", "", "UTC", []))
                    )
                if not result:
                    continue
                if any(
                    result["start"] < x["end"] and result["end"] > x["start"]
                    for x in results
                ):
                    overlap += 1
                    continue
                results.append(dict(id=event["id"], **result))
            cells[h] = {
                "raw": stats([x["raw"] for x in results]),
                "excess": stats(
                    [x["excess"] for x in results if x["excess"] is not None]
                ),
                "overlap": overlap,
                "results": results,
            }
        matrix.append(
            {
                "asset": key,
                "source": f"{data.source} · {data.exchange}" if data else None,
                "benchmark": ref,
                "benchmark_source": series[ref].source if ref in series else None,
                "cells": cells,
            }
        )
    return matrix
