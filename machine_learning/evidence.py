"""Learn corroboration from development origins only. No holdout selection."""

import numpy as np
import pandas as pd

FIELDS = {
    "Market Data": ["daily", "return_5"],
    "Technical Analysis": ["trend", "rsi", "return_20", "sigma"],
    "Fundamental Analysis": [
        "issuer_profit_growth",
        "issuer_revenue_growth",
        "issuer_roe",
    ],
    "News Sentiment": ["issuer_sentiment", "market_sentiment"],
    "Geopolitical": ["geo_risk"],
    "Macroeconomic": [
        "level_ININF",
        "level_USINF",
        "level_REPO",
        "level_REAL10Y",
        "level_DXY",
        "level_US10Y",
        "level_USD/INR",
        "change_SPX",
        "level_INDIAVIX",
    ],
    "Institutional Activity": ["level_FII", "level_DII"],
    "Commodity Intelligence": [
        "metal_ETF_FLOW",
        "metal_INVENTORY",
        "metal_DEMAND",
        "metal_SUPPLY",
        "metal_SOLAR",
        "metal_PHYSICAL",
        "metal_MINING",
        "metal_CENTRAL_BANK",
        "change_BRENT",
        "change_GOLD",
        "change_SILVER",
    ],
}


def correlation(x, y):
    pair = pd.concat([x, y], axis=1).dropna()
    if len(pair) < 15 or pair.nunique().min() < 2:
        return None
    return float(pair.iloc[:, 0].rank().corr(pair.iloc[:, 1].rank()))


def profile(frame, rows, refs, provider, observed):
    for key in FIELDS["Market Data"] + FIELDS["Technical Analysis"]:
        refs[key] = {
            "sources": [provider + " · daily closes"],
            "at": observed.isoformat(),
            "days": 4,
        }
    # Non-overlapping realised windows within each development fold.
    folds = []
    for fold in range(3):
        values = {}
        until = None
        for r in rows:
            if r["period"] != "development" or r["fold"] != fold:
                continue
            at = pd.Timestamp(r["at"])
            if until is None or at >= until:
                values[at] = r["actual"]
                until = pd.Timestamp(r["end"])
        folds.append(pd.Series(values, dtype=float))
    agents = {}
    vectors = {}
    for name, fields in FIELDS.items():
        choices = []
        for key in fields:
            if (
                key not in refs
                or key not in frame
                or not np.isfinite(frame[key].iloc[-1])
            ):
                continue
            x = frame[key].astype(float)
            past = x.shift().rolling(60, min_periods=20)
            z = ((x - past.mean()) / past.std().replace(0, np.nan)).replace(
                [np.inf, -np.inf], np.nan
            )
            correlations = [correlation(z.reindex(y.index), y) for y in folds]
            support = [int(z.reindex(y.index).count()) for y in folds]
            # The first fold selects the candidate and sign. Both later folds must confirm.
            item = {
                **refs[key],
                "field": key,
                "value": float(x.iloc[-1]),
                "samples": support,
                "correlations": correlations,
                "deviation": float(z.iloc[-1]) if pd.notna(z.iloc[-1]) else None,
            }
            choices.append(item)
            vectors[key] = z.reindex(pd.concat(folds).index)
        if choices:
            selected = max(choices, key=lambda item: abs(item["correlations"][0] or 0))
            scores = selected["correlations"]
            selected["skill"] = (
                min(abs(v) for v in scores)
                if all(v and v * scores[0] > 0 for v in scores)
                else 0.0
            )
            # Confirmation rows never select the direction or feature.
            if scores[0]:
                outcomes = pd.concat(folds[1:])
                signal = vectors[selected["field"]].reindex(outcomes.index)
                products = (signal * outcomes * np.sign(scores[0])).dropna()
                selected["aligned"] = int((products > 0).sum())
                selected["contrary"] = int((products < 0).sum())
            selected["observations"] = {
                item["field"]: item["value"] for item in choices
            }
            agents[name] = selected
    for name, a in agents.items():
        a["overlap"] = {}
        for other, b in agents.items():
            if other == name:
                continue
            rho = correlation(vectors[a["field"]], vectors[b["field"]])
            if (
                rho is None
                or abs(rho) >= 0.75
                or {name, other} == {"Market Data", "Technical Analysis"}
            ):
                a["overlap"][other] = rho
    return agents
