"""Transparent, dated equity comparisons. No prediction or imputation."""

from collections import defaultdict
from datetime import timedelta
from statistics import median

from .global_data import IST
from .market import gaps, holidays
from .technical import describe

PRESETS = {
    "Fundamentally strong stocks": "Positive earnings, ROE ≥ 15% and D/E ≤ 0.5 or lender CAR ≥ 15% with net NPA ≤ 2%",
    "Growth stocks": "Annual revenue and profit growth both ≥ 15%",
    "Low-debt companies": "Corporate D/E ≤ 0.3 with positive equity",
    "Undervalued candidates": "Profitable, P/E below peer median for corporates or P/B below peer median for lenders",
    "High momentum stocks": "20-session return ≥ 10% and RSI ≥ 60",
    "Potential breakout stocks": "Close within 3% below prior 20-session high, RSI ≥ 55",
    "Institutional accumulation": "Institutional share up ≥ 1 percentage point over the preceding quarter",
    "Improving quarterly performance": "Positive revenue and profit growth both sequentially and year over year",
    "Oversold quality stocks": "RSI ≤ 30 and passes the fundamentally strong screen",
}


def ratio(n, d, scale=1):
    return scale * n / d if n is not None and d is not None and d > 0 else None


def change(n, d):
    return 100 * (n / d - 1) if n is not None and d is not None and d > 0 else None


def mean(a, b):
    return (a + b) / 2 if a is not None and b is not None and min(a, b) > 0 else None


def period(row):
    return row.period_end.year * 12 + row.period_end.month


def dated(rows):
    by_period = defaultdict(dict)
    for row in sorted(rows, key=lambda r: r.available_at):
        by_period[row.report][
            row.id if row.report in {"guidance", "rating"} else period(row)
        ] = row
    return by_period


def previous(group, offset=0):
    r = group.get(max(group, default=0) - offset)
    return r.facts if r else {}


def valuation(f, prior, financial, price):
    get = f.get
    profit = get("profit")
    equity = get("equity")
    eps = get("eps")
    book = ratio(equity, get("shares"))
    values = {
        "profit": profit,
        "revenue": get("revenue"),
        "eps": eps,
        "pe": ratio(price, eps),
        "pb": ratio(price, book),
        "roe": ratio(profit, mean(equity, prior.get("equity")), 100),
        "dividend_yield": ratio(get("dps"), price, 100),
    }
    if not financial:

        def capital(v):
            if "equity" in v and "debt" in v:
                return v["equity"] + v["debt"]

        fcf = get("fcf")
        if fcf is None and "cfo" in f and "capex" in f:
            fcf = f["cfo"] - f["capex"]
        values.update(
            debt_equity=ratio(get("debt"), equity),
            fcf=fcf,
            operating_margin=ratio(get("operating_profit"), get("revenue"), 100),
            roce=ratio(get("operating_profit"), mean(capital(f), capital(prior)), 100),
        )
    return values


def technical(bars, exchange, at):
    if not bars:
        return {}, None
    latest = bars[-1]
    info = {"source": latest.source, "date": latest.observed_at, "basis": "raw"}
    if at - latest.observed_at > timedelta(days=5):
        return {}, info
    price = float(latest.close)
    values = {"price": price}

    rows = []
    adjusted = all(b.adjusted_close is not None for b in bars)
    if adjusted:
        info["basis"] = "adjusted"
    for b in bars:
        factor = b.adjusted_close / b.close if adjusted else 1
        rows.append(
            {
                **{
                    k: float(getattr(b, k) * factor)
                    for k in ("open", "high", "low", "close")
                },
                "observed_at": b.observed_at,
                "volume": float(b.volume) if b.volume is not None else None,
            }
        )
    if len(rows) >= 21 and not gaps(rows, "1d", IST, holidays(exchange)):
        metrics = describe(rows, "1d", "Asia/Kolkata")["values"]
        values.update(
            rsi=metrics["RSI 14"],
            momentum=change(rows[-1]["close"], rows[-21]["close"]),
            distance_to_high=change(rows[-1]["close"], metrics["Resistance"]),
        )
    return values, info


def company(rows, bars, exchange, symbol, at, splits):
    groups = dated(rows)
    years, quarters, holders = (groups[k] for k in ("annual", "quarter", "ownership"))
    filings = list(years.values()) + list(quarters.values())
    if not filings:
        return None
    current = max(filings, key=lambda r: (r.period_end, r.available_at))
    annual = previous(years)
    prior = previous(years, 12)
    q = previous(quarters)
    financial = current.industry_type != "corporate"
    signals, quote = technical(bars, exchange, at)
    fy = years[max(years)].period_end if years else None
    qe = quarters[max(quarters)].period_end if quarters else None
    today = at.astimezone(IST).date()
    stale = not fy or (today - fy).days > 550
    price = signals.get("price")
    if (
        stale
        or not quote
        or quote["date"].astimezone(IST).date() < fy
        or any(fy < d <= today for d in splits)
    ):
        price = None
    v = valuation(annual, prior, financial, price) | signals
    for k in ("revenue", "profit"):
        v[k + "_growth"] = change(annual.get(k), prior.get(k))
        v[k + "_qoq"] = change(q.get(k), previous(quarters, 3).get(k))
        v[k + "_yoy"] = change(q.get(k), previous(quarters, 12).get(k))
    v["quarter_eps"] = q.get("eps")
    if financial:
        lender = q if qe and (not fy or qe >= fy) else annual
        v.update(
            {
                k: lender.get(k)
                for k in (
                    "nim",
                    "car",
                    "gnpa",
                    "nnpa",
                    "roa",
                    "casa",
                    "cost_income",
                    "loans",
                )
            }
        )
    if qe:
        initial = min(
            r.published_at for r in rows if r.report == "quarter" and r.period_end == qe
        )
        estimates = [
            r
            for r in rows
            if r.report == "estimate"
            and r.period_end == qe
            and r.available_at < initial
        ]
        actual = min(
            (r for r in rows if r.report == "quarter" and r.period_end == qe),
            key=lambda r: r.available_at,
        ).facts.get("eps")
        if estimates and actual is not None:
            expected = max(estimates, key=lambda r: r.available_at).facts[
                "expected_eps"
            ]
            v["surprise"] = ratio(actual - expected, abs(expected), 100)
            v["expected_eps"] = expected
    own = previous(holders)
    v.update(own)
    before = previous(holders, 3)
    if "institutional" in own and "institutional" in before:
        v["holding_change"] = own["institutional"] - before["institutional"]
    profits = [previous(years, i).get("profit") for i in (0, 12, 24)]
    if None not in profits:
        v["profitable_years"] = sum(p > 0 for p in profits)
    return {
        "id": current.asset_id,
        "symbol": symbol,
        "exchange": exchange,
        "name": current.company,
        "sector": current.sector,
        "type": current.industry_type,
        "scope": current.scope,
        "fy": fy,
        "quarter": qe,
        "ownership": holders[max(holders)].period_end if holders else None,
        "stale": stale,
        "quote": quote,
        "metrics": v,
    }


def assess(x, peers, at):
    v = x["metrics"]
    lender = x["type"] != "corporate"
    multiples = "pb" if lender else "pe"
    profitability = "roa" if lender else "operating_margin"
    medians = {}
    for key in ("pe", "pb", "roe", "revenue_growth", "profit_growth", profitability):
        sample = [p["metrics"][key] for p in peers if p["metrics"].get(key) is not None]
        if sample:
            medians[key] = median(sample)
    x["peer_medians"] = medians

    def ge(k, n):
        return v.get(k) is not None and v[k] >= n

    def le(k, n):
        return v.get(k) is not None and v[k] <= n

    def positive(*keys):
        return all(v.get(k) is not None and v[k] > 0 for k in keys)

    strength = ge("car", 15) and le("nnpa", 2) if lender else le("debt_equity", 0.5)
    strong = positive("profit") and ge("roe", 15) and strength
    cheap = (
        positive("profit", multiples)
        and multiples in medians
        and v[multiples] < medians[multiples]
    )
    today = at.astimezone(IST).date()

    def recent(d):
        return d is not None and (today - d).days <= 185

    flags = [
        strong,
        ge("profit_growth", 15) and ge("revenue_growth", 15),
        not lender and le("debt_equity", 0.3),
        cheap,
        ge("momentum", 10) and ge("rsi", 60),
        ge("distance_to_high", -3) and le("distance_to_high", 0) and ge("rsi", 55),
        ge("holding_change", 1) and recent(x["ownership"]),
        positive("profit_qoq", "revenue_qoq", "profit_yoy", "revenue_yoy")
        and recent(x["quarter"]),
        strong and le("rsi", 30),
    ]
    x["screens"] = [
        k
        for i, (k, match) in enumerate(zip(PRESETS, flags, strict=True))
        if match and (not x["stale"] or i in (4, 5, 6, 7))
    ]
    # Assessments describe reported periods. Missing tests never count as passes.
    quality = [("roe", ">=", 15), ("nim", ">=", 3) if lender else ("fcf", ">", 0)]
    rules = {
        "Business quality": quality,
        "Financial strength": [("car", ">=", 15)]
        if lender
        else [("debt_equity", "<=", 0.5)],
        "Growth": [("revenue_growth", ">=", 15), ("profit_growth", ">=", 15)],
        "Valuation": [(multiples, "<", medians.get(multiples))],
        "Profitability": [(profitability, ">=", 1 if lender else 15)],
        "Debt risk · lower": [("nnpa", "<=", 2)]
        if lender
        else [("debt_equity", "<=", 0.3)],
        "Earnings consistency": [("profitable_years", ">=", 3)],
        "Institutional interest": [("holding_change", ">=", 1)],
        "Sector relative": [
            ("roe", ">", medians.get("roe")),
            ("profit_growth", ">", medians.get("profit_growth")),
        ],
    }
    results = []
    for label, tests in rules.items():
        checks = []
        for key, op, n in tests:
            value = v.get(key)
            passed = (
                None
                if value is None or n is None
                else {
                    ">=": value >= n,
                    "<=": value <= n,
                    ">": value > n,
                    "<": value < n,
                }[op]
            )
            checks.append(
                {
                    "key": key,
                    "operator": op,
                    "threshold": n,
                    "value": value,
                    "passed": passed,
                }
            )
        results.append(
            {
                "label": label,
                "checks": checks,
                "passed": None
                if any(t["passed"] is None for t in checks)
                else all(t["passed"] for t in checks),
            }
        )
    x["assessments"] = results
