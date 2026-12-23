"""Causal technical analysis on chronologically ordered, completed bars."""

from typing import Annotated
from zoneinfo import ZoneInfo

import numpy as np
import talib as ta
from fastapi import APIRouter, Query

from .auth import DB
from .market import Selection, series

technical = APIRouter(prefix="/market", tags=["Technical analysis"])
NOTES = {
    "SMA": "Arithmetic mean of closing prices over the stated bars.",
    "EMA": "Exponentially weighted closing prices with an initial simple mean.",
    "RSI": "Wilder average gains relative to losses over 14 bars. 50 is the midpoint.",
    "MACD": "EMA 12 minus EMA 26 with a nine-bar signal. Histogram is the difference.",
    "Bollinger": "20-bar mean plus or minus two population standard deviations.",
    "VWAP": "Typical price weighted by reported volume. Intraday resets by exchange date. Longer periods use a rolling 20-bar window.",
    "ATR": "Wilder average true range over 14 bars, in price units.",
    "ADX": "14-bar directional strength. ADX measures strength, not direction.",
    "Supertrend": "Trailing bands around the high-low midpoint using three times ATR 10.",
    "StochRSI": "14-bar range position of RSI 14, smoothed over three bars for K and D.",
    "Ichimoku": "9/26 range midpoints and 52-bar range. Cloud lines are displayed 26 bars later. No future close shift.",
    "OBV": "Cumulative signed reported volume starting with the first bar's volume.",
    "CCI": "20-bar typical-price deviation divided by 0.015 times mean absolute deviation.",
    "Momentum": "Close minus close 10 bars earlier.",
    "ROC": "Percentage change over 10 bars.",
    "Volume": "20-bar mean of reported volume.",
    "Volatility": "Population standard deviation of 20 log returns in percent per bar, without annualisation.",
    "Trendline": "Extrapolation from the last two confirmed five-bar pivots. The line starts after confirmation.",
    "Resistance": "Highest high of the prior 20 completed bars.",
    "Support": "Lowest low of the prior 20 completed bars.",
}


def lag(x, n=1):
    y = np.full(len(x), np.nan)
    y[n:] = x[:-n]
    return y


def supertrend(h, l, c):
    mid = (h + l) * 0.5
    width = 3 * ta.ATR(h, l, c, 10)
    upper = mid + width
    lower = mid - width
    result = np.full(len(c), np.nan)
    bullish = True
    for i in range(10, len(c)):
        if i > 10:
            if c[i - 1] <= upper[i - 1]:
                upper[i] = min(upper[i - 1], upper[i])
            if c[i - 1] >= lower[i - 1]:
                lower[i] = max(lower[i - 1], lower[i])
            if bullish and c[i] < lower[i]:
                bullish = False
            elif not bullish and c[i] > upper[i]:
                bullish = True
        result[i] = lower[i] if bullish else upper[i]
    return result


def pivot_line(x, high):
    pivots = []
    line = np.full(len(x), np.nan)
    for i in range(4, len(x)):
        k = i - 2
        window = x[k - 2 : k + 3]
        if (
            x[k] == (max(window) if high else min(window))
            and (window == x[k]).sum() == 1
        ):
            pivots.append(k)
        if len(pivots) >= 2:
            a, b = pivots[-2:]
            line[i] = x[b] + (x[b] - x[a]) * (i - b) / (b - a)
    return pivots, line


def rolling_volume_sum(values):
    """A missing volume invalidates only windows that contain it."""
    finite = np.isfinite(values)
    complete = ta.SUM(finite.astype(float), 20) == 20
    return np.where(complete, ta.SUM(np.where(finite, values, 0.0), 20), np.nan)


def volume_weighted(bars, h, l, c, v, frame, zone):
    typical = (h + l + c) / 3
    if frame in {"1d", "1w", "1mo"}:
        total = rolling_volume_sum(v)
        return np.divide(
            rolling_volume_sum(typical * v),
            total,
            out=np.full(len(v), np.nan),
            where=total > 0,
        )
    output = np.full(len(v), np.nan)
    last = None
    for i, b in enumerate(bars):
        day = b["observed_at"].astimezone(zone).date()
        if day != last:
            total = amount = 0.0
            last = day
        total += v[i]
        amount += typical[i] * v[i]
        if total:
            output[i] = amount / total
    return output


def describe(bars, frame, timezone):
    if not bars:
        return None
    o, h, l, c, v = (
        np.asarray([b[k] for b in bars], dtype=float)
        for k in ("open", "high", "low", "close", "volume")
    )
    n = len(c)

    def mid(period):
        return (ta.MAX(h, period) + ta.MIN(l, period)) * 0.5

    sma = ta.SMA(c, 20)
    slow = ta.SMA(c, 50)
    rsi = ta.RSI(c, 14)
    macd, signal, hist = ta.MACD(c, 12, 26, 9)
    upper, middle, lower = ta.BBANDS(c, 20, 2, 2)
    k, d = ta.STOCH(rsi, rsi, rsi, 14, 3, 0, 3, 0)
    conversion, base = mid(9), mid(26)
    highs, ceiling = pivot_line(h, True)
    lows, floor = pivot_line(l, False)
    support = lag(ta.MIN(l, 20))
    resistance = lag(ta.MAX(h, 20))
    # A gap disables cumulative volume from that point forward only.
    known = np.logical_and.accumulate(np.isfinite(v)) & np.logical_or.accumulate(v > 0)
    volume_ok = bool(known[-1])
    volume_mean = rolling_volume_sum(v) / 20
    lines = {
        "SMA 20": sma,
        "SMA 50": slow,
        "SMA 200": ta.SMA(c, 200),
        "EMA 20": ta.EMA(c, 20),
        "EMA 50": ta.EMA(c, 50),
        "RSI 14": rsi,
        "MACD": macd,
        "MACD signal": signal,
        "MACD histogram": hist,
        "Bollinger upper": upper,
        "Bollinger middle": middle,
        "Bollinger lower": lower,
        "VWAP": volume_weighted(bars, h, l, c, v, frame, ZoneInfo(timezone)),
        "ATR 14": ta.ATR(h, l, c, 14),
        "ADX 14": ta.ADX(h, l, c, 14),
        "Supertrend": supertrend(h, l, c),
        "StochRSI K": k,
        "StochRSI D": d,
        "Ichimoku conversion": conversion,
        "Ichimoku base": base,
        "Ichimoku span A": lag((conversion + base) / 2, 26),
        "Ichimoku span B": lag(mid(52), 26),
        "OBV": np.where(known, ta.OBV(c, v), np.nan),
        "CCI 20": ta.CCI(h, l, c, 20),
        "Momentum 10": ta.MOM(c, 10),
        "ROC 10": ta.ROC(c, 10),
        "Volume SMA 20": volume_mean,
        "Volatility 20": 100 * ta.STDDEV(np.log(c / lag(c)), 20),
        "Support": support,
        "Resistance": resistance,
        "Trendline highs": ceiling,
        "Trendline lows": floor,
    }
    patterns = []
    if c[-1] > resistance[-1]:
        patterns.append("20-bar breakout")
    if c[-1] < support[-1]:
        patterns.append("20-bar breakdown")
    if n >= 2:
        if l[-1] > h[-2]:
            patterns.append("Gap up")
        if h[-1] < l[-2]:
            patterns.append("Gap down")
        if sma[-2] <= slow[-2] and sma[-1] > slow[-1]:
            patterns.append("Bullish 20/50 crossover")
        if sma[-2] >= slow[-2] and sma[-1] < slow[-1]:
            patterns.append("Bearish 20/50 crossover")
        if volume_mean[-2] > 0 and v[-1] > 2 * volume_mean[-2]:
            patterns.append("Volume spike")
    if n >= 20 and (max(h[-20:]) - min(l[-20:])) / c[-1] < 0.04:
        patterns.append("20-bar consolidation")
    for indexes, x, top in [(highs, h, True), (lows, l, False)]:
        if len(indexes) < 2 or n - indexes[-1] > 12:
            continue
        a, b = indexes[-2:]
        if b - a >= 4 and abs(x[a] / x[b] - 1) < 0.015:
            patterns.append("Possible double top" if top else "Possible double bottom")
        if top and x[b] > x[a] and rsi[b] < rsi[a]:
            patterns.append("Bearish RSI divergence")
        if not top and x[b] < x[a] and rsi[b] > rsi[a]:
            patterns.append("Bullish RSI divergence")
        if len(indexes) >= 3:
            left = indexes[-3]
            if abs(x[left] / x[b] - 1) < 0.02:
                if top and x[a] > 1.02 * max(x[left], x[b]):
                    patterns.append("Possible head and shoulders")
                if not top and x[a] < 0.98 * min(x[left], x[b]):
                    patterns.append("Possible inverse head and shoulders")
    for name, fn in [
        ("Doji", ta.CDLDOJI),
        ("Hammer", ta.CDLHAMMER),
        ("Engulfing", ta.CDLENGULFING),
        ("Shooting star", ta.CDLSHOOTINGSTAR),
    ]:
        if fn(o, h, l, c)[-1]:
            patterns.append(name)
    # One vote per independent evidence family. Volatility and pattern flags never vote.
    votes = {
        "trend": int(np.sign(sma[-1] - slow[-1])) if n >= 50 else None,
        "momentum": (1 if rsi[-1] > 55 else -1 if rsi[-1] < 45 else 0)
        if n >= 15
        else None,
        "volume": int(np.sign(lines["OBV"][-1] - lines["OBV"][-11]))
        if volume_ok and n >= 11 and known[-11]
        else None,
    }
    score = sum(x for x in votes.values() if x is not None) if n >= 50 else None

    def number(value):
        return round(float(value), 8) if np.isfinite(value) else None

    return {
        "values": {name: number(x[-1]) for name, x in lines.items()},
        "lines": {name: [number(v) for v in x] for name, x in lines.items()},
        "notes": NOTES,
        "patterns": patterns,
        "votes": votes,
        "score": score,
        "volume_available": volume_ok,
        "bars_used": n,
    }


@technical.get("/technical")
def analysis(conn: DB, selection: Annotated[Selection, Query()]):
    """Compute on a closed as-of window. No data or predictions are generated."""
    current = series(conn, selection)
    snapshot = selection.model_copy(update={"as_of": current["as_of"]})
    comparison = {}
    for frame in dict.fromkeys([selection.timeframe, "1d", "1w", "1mo"]):
        data = (
            current
            if frame == selection.timeframe
            else series(conn, snapshot.model_copy(update={"timeframe": frame}))
        )
        metrics = describe(data["bars"], frame, data["timezone"])
        if frame == selection.timeframe:
            current["analysis"] = metrics
        comparison[frame] = {
            "score": metrics["score"] if metrics else None,
            "count": len(data["bars"]),
            "stale": data["stale"],
            "gaps": data["suspected_gaps"],
        }
    return {**current, "comparison": comparison}
