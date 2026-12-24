"""One-factor historical stress tests. No synthetic prices or unconditional forecasts."""

from datetime import timedelta
from itertools import pairwise

import numpy as np

from .geo_api import latest, risk
from .geo_study import ALIASES, SECTOR, contiguous, prices
from .global_api import read_inputs
from .global_engine import replay
from .market import holidays
from .metal_api import defaults, inputs
from .metal_engine import Tape

# Defaults are hypothetical user controls, never stored observations.
SHOCKS = {
    "Crude oil": ("BRENT", 20, "%"),
    "USD/INR": ("USD/INR", 5, "%"),
    "Federal Reserve": ("FEDHIGH", -25, "bp"),
    "RBI": ("REPO", 25, "bp"),
    "Global recession": ("USGDP", -2, "pp"),
    "Geopolitical escalation": ("GEO", 10, "index points"),
    "FII selling": ("FII", -5000, "INR crore"),
    "Gold demand": ("PHYSICAL", 10, "%"),
}


def drivers(conn, at, key):
    if key in ("GEO", "PHYSICAL"):
        groups, events, _ = inputs(conn, at, True)
        if key == "GEO":
            trusted = [e for e in events if e["reliability"] >= 0.6]
            return (
                lambda ts: [risk(latest(trusted, t), t) for t in ts],
                "Geopolitical risk index · reliable events",
                False,
            )
        tape = Tape(defaults(groups), [], [])

        def physical(ts):
            tape = Tape(defaults(groups), [], [])
            values = []
            for t in ts:
                tape.advance(t)
                p = tape.get(key)
                values.append(p.value if p else None)
            return values

        return (
            physical,
            "Gold physical demand · "
            + (tape.groups[key][0].source if key in tape.groups else "unavailable"),
            False,
        )
    data, _ = read_inputs(conn, at)
    rows = data.get(key, [])

    def releases(ts):
        return [change for _, _, change in replay(key, rows, ts)]

    return releases, key + " · " + (rows[0].source if rows else "unavailable"), True


def fit(pairs, shock):
    out = {"samples": len(pairs), "cases": None}
    if pairs:
        x, y = np.array(pairs, dtype=float).T
        out["range"] = [float(x.min()), float(x.max())]
    if len(pairs) < 20:
        return {**out, "reason": "Fewer than 20 non-overlapping observations."}
    if np.ptp(x) < 1e-9 or np.unique(x).size < 3:
        return {**out, "reason": "Too little variation in this factor."}
    beta = float(np.dot(x - x.mean(), y - y.mean()) / np.sum((x - x.mean()) ** 2))
    alpha = float(y.mean() - beta * x.mean())
    residual = y - alpha - beta * x
    out.update(
        slope=beta, r2=float(1 - residual.var() / y.var()) if y.var() > 1e-12 else None
    )
    if not x.min() <= shock <= x.max():
        return {**out, "reason": "Shock outside observed range. No extrapolation."}
    center = alpha + beta * shock
    cases = center + np.quantile(residual, [0.1, 0.5, 0.9])
    if min(cases) <= -100:
        return {**out, "reason": "Model implied an invalid price."}
    return {
        **out,
        "cases": dict(zip(("Pessimistic", "Base", "Optimistic"), cases.tolist())),
    }


def estimate(series, driver, key, shock, h):
    get, source, changes = driver
    rows = series.rows
    closed = holidays(series.exchange)
    values = get([p.at for p in rows])
    if not changes:
        values = [None] + [
            (
                None
                if a is None or b is None or (key == "PHYSICAL" and a <= 0)
                else b - a
                if key == "GEO"
                else 100 * (b / a - 1)
            )
            for a, b in pairwise(values)
        ]
    pairs = []
    free = 1
    for i in range(1, len(rows) - h):
        x = values[i]
        if (
            i < free
            or x is None
            or (key in ("PHYSICAL", "REPO", "FEDHIGH", "USGDP") and abs(x) < 1e-10)
        ):
            continue
        if not contiguous(rows[i - 1 : i + h + 1], series.zone, closed):
            continue
        if any(p.known > p.at + timedelta(hours=12) for p in rows[i - 1 : i + h + 1]):
            continue
        pairs.append((x, 100 * (rows[i + h].value / rows[i].value - 1)))
        free = i + h
    return {
        **fit(pairs, shock),
        "source": source + " / " + series.source,
        "at": rows[-1].at,
    }


def simulate(conn, at, asset, h, factor, shock, sectors=False):
    key, default, unit = SHOCKS[factor]
    shock = default if shock is None else shock
    targets = set(SECTOR.values()) if sectors else {ALIASES.get(asset, asset)}
    data = prices(conn, at, targets)
    driver = drivers(conn, at, key) if data else None
    results = {}
    for name in sorted(targets):
        if name in data:
            results[name] = estimate(data[name], driver, key, shock, h)
    return {
        "factor": factor,
        "shock": shock,
        "unit": unit,
        "horizon": h,
        "results": results,
        "hypothetical": True,
    }
