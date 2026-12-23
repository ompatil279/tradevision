"""Metrics for out-of-sample rows, separate from execution assumptions."""

from datetime import datetime
from itertools import pairwise

import numpy as np

from .simulation import SessionBar, Strategy, choice, direction, simulate

REGIMES = [
    "Bull",
    "Bear",
    "Sideways",
    "Crash",
    "High volatility",
    "Geopolitical crisis",
    "Rate change",
    "Election",
    "Inflation",
]


def scores(rows, name):
    actual = np.array([direction(r["actual"], r["band"]) for r in rows])
    predicted = np.array([choice(r, name) for r in rows])
    matrix = np.zeros((3, 3))
    np.add.at(matrix, (actual, predicted), 1)
    precision = matrix.diagonal() / np.maximum(matrix.sum(0), 1)
    recall = matrix.diagonal() / np.maximum(matrix.sum(1), 1)
    result = {
        "n": len(rows),
        "accuracy": float((actual == predicted).mean()),
        "precision": float(precision.mean()),
        "recall": float(recall.mean()),
        "f1": float(
            np.mean(2 * precision * recall / np.maximum(precision + recall, 1e-15))
        ),
    }
    if name in rows[0]["returns"]:
        errors = np.array([r["returns"][name] - r["actual"] for r in rows])
        result.update(
            mae=float(np.abs(errors).mean()), rmse=float(np.sqrt(np.mean(errors**2)))
        )
    if name in rows[0]["probabilities"]:
        p = np.array([r["probabilities"][name] for r in rows])
        bins = []
        ids = np.minimum((p.max(1) * 10).astype(int), 9)
        for i in np.unique(ids):
            mask = ids == i
            bins.append(
                {
                    "count": int(mask.sum()),
                    "confidence": float(p[mask].max(1).mean()),
                    "accuracy": float((actual[mask] == predicted[mask]).mean()),
                }
            )
        result.update(
            calibration=bins,
            brier=float(np.mean(((p - np.eye(3)[actual]) ** 2).sum(1))),
            ece=sum(abs(b["confidence"] - b["accuracy"]) * b["count"] for b in bins)
            / len(rows),
        )
    return result


def evaluate(archive, s):
    rows = [
        r
        for r in archive["rows"]
        if r["period"] == s.period
        and (not s.start or r["day"] >= str(s.start))
        and (not s.end or r["end_day"] <= str(s.end))
    ]
    if not rows:
        raise ValueError("No fully matured outcomes in this range")
    names = list(dict.fromkeys([*rows[0]["returns"], *rows[0]["probabilities"]]))
    if s.model not in names:
        raise ValueError("Unknown model")
    comparison = {k: scores(rows, k) for k in names}
    regimes = {}
    for label in REGIMES:
        part = [r for r in rows if label in r["regimes"]]
        regimes[label] = scores(part, s.model) if part else {"n": 0}
    vol = {}
    for k in ("volatility", "trailing"):
        delta = np.array([r[k] - r["realized"] for r in rows])
        vol[k] = {
            "mae": float(np.abs(delta).mean()),
            "rmse": float(np.sqrt(np.mean(delta**2))),
        }
    points = [
        {
            "day": r["day"],
            "actual": r["actual"],
            "estimate": r["returns"].get(s.model),
            "predicted": choice(r, s.model),
            "observed": direction(r["actual"], r["band"]),
            "regimes": r["regimes"],
        }
        for r in rows
    ]
    failures = [p for p in points if p["observed"] != p["predicted"]]
    report = {
        "comparison": comparison,
        "regimes": regimes,
        "points": points,
        "volatility": vol,
        "garch_sessions": sum(r["vol_method"].startswith("GARCH") for r in rows),
        "interval_coverage": sum(
            r["interval"][0] <= r["actual"] <= r["interval"][1] for r in rows
        )
        / len(rows),
        "failures": sorted(
            failures, key=lambda p: -abs(p["actual"] - (p["estimate"] or 0))
        )[:25],
        "misses": len(failures),
        "execution_error": "No verified execution tape supplied",
    }
    if archive["bars"]:
        bars = [
            SessionBar.model_validate(b)
            for b in archive["bars"]
            if rows[0]["day"] < b["day"] <= rows[-1]["end_day"]
        ]
        try:
            if not bars or bars[-1].day.isoformat() != rows[-1]["end_day"]:
                raise ValueError("Execution tape does not cover this range")
            if datetime.fromisoformat(rows[0]["at"]) >= bars[0].open_at:
                raise ValueError("First signal missed next open")
            if any(
                b["session"] != a["session"] + 1 and a["fold"] == b["fold"]
                for a, b in pairwise(rows)
            ):
                raise ValueError("Gaps in forecast origins within a fold")
            for model in [*names, "Buy and hold"]:
                result = simulate(
                    rows,
                    bars,
                    archive["horizon"],
                    s.model_copy(update={"model": model}),
                )
                comparison.setdefault(model, {})["strategy"] = result["stats"]
                if model == s.model:
                    report["execution"] = result
                if model == "Buy and hold":
                    report["benchmark"] = result["curve"]
            report["execution_error"] = None
        except ValueError as exc:
            report["execution_error"] = str(exc)
    return report


def gates(archive):
    # Never accept a custom date range or optimized execution policy here.
    result = evaluate(archive, Strategy(period="holdout"))
    c = result["comparison"]
    e = c["Ensemble"]
    strat = e.get("strategy", {})
    checks = {
        "252 holdout origins": e["n"] >= 252,
        "Lower RMSE than return baselines": e["rmse"]
        < min(
            c[k]["rmse"]
            for k in ("Random walk", "Historical mean", "Momentum", "Linear")
        ),
        "Lower Brier than probability baselines": e["brier"]
        < min(c[k]["brier"] for k in ("Class prior", "Logistic")),
        "Calibration error at most 5%": e["ece"] <= 0.05,
        "Interval coverage 70–90%": 0.7 <= result["interval_coverage"] <= 0.9,
        "Complete execution": not result["execution_error"],
        "30 closed trades": strat.get("trades", 0) >= 30,
        "Positive net return above benchmark": strat.get("net_pct", 0)
        > max(0, c.get("Buy and hold", {}).get("strategy", {}).get("net_pct", 0)),
        "Sharpe above one": (strat.get("sharpe") or 0) > 1,
        "Drawdown within 20%": strat.get("max_drawdown_pct", -100) >= -20,
    }
    return {
        "checks": checks,
        "status": "Validated" if all(checks.values()) else "Experimental",
    }
