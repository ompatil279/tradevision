"""Point-in-time features and descriptive statistics. No market-data I/O."""

import itertools
from bisect import insort
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from math import sqrt
from statistics import stdev

import numpy as np

from .global_data import CAT, IST
from .market import holidays

WINDOWS = (7, 30, 90, 252, 756)
LAGS = (-3, -2, -1, 0, 1, 2, 3)


@dataclass(frozen=True)
class Point:
    observed: datetime
    published: datetime
    available: datetime
    value: float
    source: str
    timing: str = "exact"

    @property
    def known(self):
        return max(self.observed, self.published, self.available)


def premarket(day: date):
    return datetime.combine(day, time(8, 45), IST)


def move(key, current, previous):
    kind = CAT[key][3]
    if current is None:
        return None
    if kind == "INR cr":
        return current
    if previous is None:
        return None
    if kind == "%":
        return 100 * (current / previous - 1) if previous > 0 else None
    return (current - previous) * (100 if kind == "bp" else 1)


def valid(key, point, at):
    return point is not None and at - point.observed <= timedelta(days=CAT[key][4])


def replay(key, rows, cutoffs):
    """Forward-only cursor. A release contributes at most one innovation per session."""
    ordered = sorted(rows, key=lambda x: (x.known, x.observed))
    known = {}
    stamps = []
    index = 0
    previous = None
    samples = []
    for at in cutoffs:
        while index < len(ordered) and ordered[index].known <= at:
            point = ordered[index]
            if point.observed not in known:
                insort(stamps, point.observed)
            known[point.observed] = point
            index += 1
        current = known[stamps[-1]] if stamps else None
        prior = known[stamps[-2]] if len(stamps) > 1 else None
        delta = None
        if current is not None and current != previous and valid(key, current, at):
            # An in-period revision changes the prior known value, not the prior period.
            baseline = (
                previous
                if previous and current.observed == previous.observed
                else prior
            )
            if CAT[key][3] == "INR cr" or (
                baseline
                and current.observed - baseline.observed
                <= timedelta(days=CAT[key][4] * 2)
            ):
                delta = move(key, current.value, baseline.value if baseline else None)
        samples.append((current, prior, delta))
        previous = current
    return samples


def coefficient(x, y, window, lag=0):
    """Positive lag pairs earlier X with later Y, wholly inside the trailing window."""
    if len(x) != len(y):
        raise ValueError("Alignment required")
    a = np.asarray(x[-window:], dtype=float)
    b = np.asarray(y[-window:], dtype=float)
    if lag > 0:
        a, b = a[:-lag], b[lag:]
    if lag < 0:
        a, b = a[-lag:], b[:lag]
    mask = np.isfinite(a) & np.isfinite(b)
    a, b = a[mask], b[mask]
    count = len(a)
    r = None
    if len(x) >= window and count >= 5 and np.ptp(a) > 1e-12 and np.ptp(b) > 1e-12:
        a = a - a.mean()
        b = b - b.mean()
        r = round(float(np.clip((a @ b) / sqrt(float((a @ a) * (b @ b))), -1, 1)), 6)
    return {"r": r, "n": count}


def regime(prices, breadth, vix):
    trend = volatility = risk = "Insufficient data"
    sigma = momentum = drawdown = None
    if len(prices) >= 21:
        panel = np.asarray(prices[-21:], dtype=float)
        sigma = 100 * sqrt(252) * stdev(np.diff(np.log(panel)))
        momentum = round(float(100 * (panel[-1] / panel[0] - 1)), 10)
        drawdown = round(float(100 * (panel[-1] / max(panel) - 1)), 10)
        trend = (
            "Bullish" if momentum > 2 else "Bearish" if momentum < -2 else "Sideways"
        )
        volatility = (
            "High volatility"
            if sigma >= 22
            else "Low volatility"
            if sigma <= 12
            else "Normal volatility"
        )
    if breadth is not None:
        risk = "Risk-on" if breadth >= 65 else "Risk-off" if breadth <= 35 else "Mixed"
    crisis = None
    if sigma is not None:
        crisis = bool(
            drawdown <= -10 and (sigma >= 35 or (vix is not None and vix >= 40))
        )
    return {
        "trend": trend,
        "volatility": volatility,
        "risk": risk,
        "crisis": crisis,
        "annualized": sigma,
        "return20": momentum,
        "drawdown": drawdown,
    }


def session_grid(observed):
    """Keep missing sessions on the lag axis and preserve actual special sessions."""
    if not observed:
        return []
    closed = holidays("NSE")
    day = min(observed)
    last = max(observed)
    result = []
    while day <= last:
        if day in observed or (day.weekday() < 5 and day not in closed):
            result.append(day)
        day += timedelta(days=1)
    return result


def target_data(rows, cutoff):
    # Label a session with its first published close. Never backfill later revisions.
    first = {}
    for p in sorted(rows, key=lambda x: x.known):
        day = p.observed.astimezone(IST).date()
        if p.known <= cutoff and day < cutoff.astimezone(IST).date():
            first.setdefault(day, p)
    days = session_grid(set(sorted(first)[-820:]))[-820:]
    dates = days[1:]
    returns = []
    for left, right in zip(days, dates, strict=False):
        if left not in first or right not in first:
            returns.append(None)
            continue
        a, b = first[left], first[right]
        returns.append(
            move("NIFTY", b.value, a.value)
            if (right - left).days <= 7
            and a.known <= premarket(right)
            and premarket(right) < b.observed
            and b.known <= premarket(right + timedelta(days=1))
            else None
        )
    return dates, returns


def analyse(dataset, cutoff, focus, window):
    dates, targets = target_data(dataset.get("NIFTY", []), cutoff)
    times = [premarket(d) for d in dates] + [cutoff]
    snapshots = []
    matrix = {}
    advances = []
    latest = {}
    for key, (name, group, unit, change, _) in CAT.items():
        points = dataset.get(key, [])
        samples = replay(key, points, times)
        p, prev, _ = samples[-1]
        delta = move(key, p.value, prev.value if prev else None) if p else None
        fresh = valid(key, p, cutoff)
        if fresh:
            latest[key] = p.value
            if (
                group == "Equities"
                and key not in {"NIFTY", "GIFT"}
                and delta is not None
                and prev
                and p.observed - prev.observed <= timedelta(days=7)
            ):
                advances.append(1 if delta > 0 else 0.5 if delta == 0 else 0)
        snapshots.append(
            {
                "key": key,
                "name": name,
                "group": group,
                "unit": unit,
                "change_unit": change,
                "value": p.value if p else None,
                "change": delta,
                "status": "missing" if not p else "current" if fresh else "stale",
                "source": p.source if p else None,
                "observed_at": p.observed if p else None,
                "available_at": p.available if p else None,
                "published_at": p.published if p else None,
                "timing": p.timing if p else None,
            }
        )
        x = [s[2] for s in samples[:-1]]
        matrix[key] = {w: coefficient(x, targets, w) for w in WINDOWS}
        if key == focus:
            lagged = {l: coefficient(x, targets, window, l) for l in LAGS}
            rolling = [
                {"day": dates[i - 1], **coefficient(x[:i], targets[:i], window)}
                for i in range(max(window, len(dates) - 59), len(dates) + 1)
            ]
    breadth = 100 * sum(advances) / len(advances) if len(advances) >= 3 else None
    prices = {}
    for p in sorted(dataset.get("NIFTY", []), key=lambda p: p.known):
        if p.known <= cutoff:
            prices[p.observed.astimezone(IST).date()] = p.value
    recent = sorted(prices)[-21:]
    contiguous = recent == session_grid(set(recent)) and all(
        (b - a).days <= 7 for a, b in itertools.pairwise(recent)
    )
    trend_prices = (
        [prices[k] for k in recent] if "NIFTY" in latest and contiguous else []
    )
    state = regime(trend_prices, breadth, latest.get("VIX"))
    return {
        "cutoff": cutoff,
        "sessions": len(dates),
        "last_session": dates[-1] if dates else None,
        "series": snapshots,
        "sentiment": breadth,
        "constituents": len(advances),
        "regime": state,
        "matrix": matrix,
        "lags": lagged,
        "rolling": rolling,
        "focus": focus,
        "window": window,
    }


def briefing(data):
    day = data["cutoff"].astimezone(IST)
    lines = [
        f"India pre-market | {day:%d %b %Y · %H:%M IST}",
        "Illustrative scenario" if data["demo"] else "Stored observations only",
    ]
    by = {item["key"]: item for item in data["series"] if item["status"] == "current"}
    regime = data["regime"]
    lines.append(
        f"NIFTY trend: {regime['trend']}. Volatility: {regime['volatility']}. Global breadth: {regime['risk']} ({data['constituents']} indices)."
    )
    if regime["crisis"]:
        lines.append("Crisis screen triggered by drawdown and volatility.")
    if "NIFTY" not in by:
        lines.append("No fresh NIFTY close. Domestic regime unavailable.")
    for key, channel in [
        (
            "GIFT",
            "Compare with the domestic open. This is a futures move, not an opening-gap estimate.",
        ),
        ("USD/INR", "A rise implies a weaker rupee and more expensive dollar imports."),
        ("BRENT", "Higher oil can raise energy import costs."),
        ("WTI", "Check energy-sensitive sectors and refiners."),
        ("US10Y", "Watch financing conditions for rate-sensitive shares."),
        ("INDIAVIX", "Watch implied volatility around the open."),
        ("FII", "Review foreign participation alongside domestic flows."),
        ("DII", "Compare domestic support with foreign flows."),
    ]:
        item = by.get(key)
        if item and item["change"] is not None:
            lines.append(
                f"{item['name']} {item['change']:+.2f} {item['change_unit']} · {item['source']}. {channel}"
            )
    imminent = [e for e in data["calendar"] if e["scheduled"]]
    for event in imminent[:4]:
        lines.append(
            f"Scheduled: {event['key']} {event['time'].astimezone(IST):%d %b %H:%M IST} · {event['source']}"
        )
    lines.append(
        f"{len(by)} of {len(CAT)} series within freshness limits. Missing or stale observations are excluded from current signals."
    )
    lines.append(
        "These associations do not establish causality or predict the opening price."
    )
    return lines
