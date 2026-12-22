"""Explicit, deterministic fixture. Never written to a production table."""

from datetime import datetime, time, timedelta
from random import Random
from zoneinfo import ZoneInfo

from .global_data import CAT, IST
from .global_engine import Point


def demo(cutoff):
    rng = Random(606)
    values = {k: [] for k in CAT}
    dates = []
    day = cutoff.date() - timedelta(days=1)
    while len(dates) < 825:
        if day.weekday() < 5:
            dates.append(day)
        day -= timedelta(days=1)
    dates.reverse()
    base = {
        "SPX": 5000,
        "NASDAQ": 18000,
        "NIFTY": 23000,
        "GIFT": 23100,
        "DJIA": 41000,
        "VIX": 17,
        "INDIAVIX": 14,
        "GOLD": 3200,
        "SILVER": 32,
        "USD/INR": 84,
        "DXY": 102,
        "WTI": 75,
        "BRENT": 80,
        "USCPI": 300,
        "INCPI": 175,
        "WALCL": 7000000,
        "M2": 21000,
        "ECB": 6300000,
        "RRP": 500,
    }
    levels = {
        k: base.get(k, 18000 if g == "Equities" else 51 if u == "points" else 4)
        for k, (_, g, u, *_) in CAT.items()
    }
    previous = 0
    for i, day in enumerate(dates):
        factor = rng.gauss(0.04, 0.8)
        for k, (_, g, unit, change, age) in CAT.items():
            cadence = 63 if age > 150 else 21 if age >= 30 else 5 if age > 10 else 1
            if (len(dates) - 1 - i) % cadence:
                continue
            zone, hour = "America/New_York", 16
            if k in {
                "NIFTY",
                "INDIAVIX",
                "GIFT",
                "USD/INR",
                "FII",
                "DII",
                "REPO",
                "INCPI",
                "ININF",
                "INGDP",
                "INGDP_A",
                "INPMI",
                "INUR",
            }:
                zone, hour = "Asia/Kolkata", 16
            elif k in {"DAX", "CAC", "FTSE", "STOXX", "ECB"}:
                zone, hour = "Europe/London", 17
            elif k in {"NIKKEI", "HSI", "SSE", "KOSPI", "ASX"}:
                zone, hour = "Asia/Tokyo", 16
            stamp = datetime.combine(day, time(hour), ZoneInfo(zone))
            if g == "Flows":
                levels[k] = round(rng.gauss(0, 1800))
            elif g == "Volatility":
                levels[k] = max(9, base[k] - 2 * factor + rng.gauss(0, 1))
            elif change == "%":
                common = (
                    0.48 * previous
                    if k == "NIFTY"
                    else 0.8 * factor
                    if g == "Equities"
                    else -0.14 * factor
                )
                levels[k] *= 1 + (common + rng.gauss(0, 0.55)) / 100
            else:
                levels[k] += rng.gauss(0, 0.025)
            known = stamp + timedelta(minutes=15)
            values[k].append(Point(stamp, known, known, round(levels[k], 5), "Demo"))
        previous = factor
    schedule = [
        {
            "key": k,
            "scheduled": True,
            "time": datetime.combine(
                cutoff.date() + timedelta(days=i), time(14 + i), IST
            ),
            "source": "Demo",
            "value": None,
        }
        for i, k in enumerate(["INPMI", "USINF", "REPO", "UNRATE"])
    ]
    return values, schedule
