"""Independent feature builders. Indicators are historical observations only."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from itertools import pairwise
from math import log, sqrt
from statistics import median, stdev

from .geo_api import latest, risk
from .global_data import CAT, IST
from .market import holidays
from .metal_data import SPECS
from .news import aggregate

DAY = timedelta(days=1)
TROY = 31.1034768
HORIZONS = (1, 3, 5, 21, 63)
GOLD = (
    "DXY",
    "REAL10Y",
    "EFFR",
    "FEDLOW",
    "FEDHIGH",
    "USINF",
    "ININF",
    "CENTRAL_BANK",
    "ETF_FLOW",
    "GEPUCURRENT",
    "USD/INR",
    "DUTY",
    "PHYSICAL",
    "FESTIVAL",
    "WEDDING",
)
SILVER = (
    "DXY",
    "US10Y",
    "REAL10Y",
    "EFFR",
    "USD/INR",
    "INDPRO",
    "INPMI",
    "USPMI",
    "CNPMI",
    "SOLAR",
    "ELECTRONICS",
    "EV",
    "MINING",
    "INVENTORY",
    "SUPPLY",
    "DEMAND",
)


@dataclass(frozen=True)
class Reading:
    observed: datetime
    known: datetime
    value: float
    source: str
    expiry: date | None = None


def spec(key):
    if key in SPECS:
        return SPECS[key]
    label, _, unit, _, age = CAT[key]
    return label, unit, age


def day(row):
    return row.observed.astimezone(UTC).date()


def convert(metal, usd, fx):
    return usd * fx * (10 if metal == "GOLD" else 1000) / TROY


def change(new, old):
    return (new / old - 1) * 100 if old else None


def continuous(a, b, closed):
    now = day(a) + DAY
    if day(b) <= day(a) or day(b) - day(a) > 8 * DAY:
        return False
    while now < day(b):
        if now.weekday() < 5 and now not in closed:
            return False
        now += DAY
    return True


def volatility(rows, monthly=False):
    n, frequency = (12, 12) if monthly else (20, 252)
    if len(rows) <= n:
        return None
    closes = rows[-n - 1 :]
    if monthly:
        if any(month(b) - month(a) != 1 for a, b in pairwise(closes)):
            return None
    else:
        closed = holidays("METALS")
        if not all(continuous(a, b, closed) for a, b in pairwise(closes)):
            return None
    return (
        100
        * sqrt(frequency)
        * stdev(log(b.value / a.value) for a, b in pairwise(closes))
    )


def month(r):
    return day(r).year * 12 + day(r).month


def seasonality(rows):
    return [
        {"period": day(b).isoformat()[:7], "return_pct": change(b.value, a.value)}
        for a, b in pairwise(rows)
        if month(b) - month(a) == 1
    ]


def history(rows):
    """Use the latest vintage per observation in a single series."""
    versions = {}
    for r in sorted(rows, key=lambda x: x.known):
        versions[r.observed] = r
    return [versions[t] for t in sorted(versions)]


class Tape:
    """Incremental as-of cursor. Each named series keeps its own latest period."""

    def __init__(self, groups, events, articles):
        self.groups = groups
        self.events = events
        self.articles = articles
        self.pending = sorted(
            ((r.known, k, r) for k, rows in groups.items() for r in rows),
            key=lambda x: x[0],
            reverse=True,
        )
        self.seen = defaultdict(dict)
        self.at = None
        self.newest = {}

    def advance(self, at):
        if self.at and at < self.at:
            raise ValueError("Cutoffs must be chronological")
        self.at = at
        while self.pending and self.pending[-1][0] <= at:
            _, k, r = self.pending.pop()
            self.seen[k][r.observed] = r
            if k not in self.newest or r.observed >= self.newest[k].observed:
                self.newest[k] = r

    def get(self, key, include_stale=False):
        rows = self.seen.get(key)
        if not rows:
            return None
        p = self.newest[key]
        if include_stale or self.at - p.observed <= spec(key)[2] * DAY:
            return p
        return None

    def context(self, metal):
        today = self.at.astimezone(IST).date()
        contracts = [
            r
            for k, r in self.newest.items()
            if k.startswith(metal + "_MCX:")
            and r.expiry >= today
            and self.at - r.observed <= 4 * DAY
        ]
        front = min(
            contracts,
            key=lambda r: (r.expiry, -r.observed.timestamp(), r.source),
            default=None,
        )
        events = latest(self.events, self.at)
        mentions = [
            r
            for r in self.articles
            if self.at - 7 * DAY < r.observed_at <= self.at
            and max(r.available_at, r.ingested_at) <= self.at
            and metal.title() in r.intelligence["assets"]
        ]
        return {
            "mcx_price_inr": front.value if front else None,
            "mcx_contract": front.source if front else None,
            "mcx_expiry": front.expiry if front else None,
            "geo_risk": risk(events, self.at),
            "sentiment": aggregate(mentions, self.at, metal.title()),
            "mentions": len(mentions),
        }

    def values(self, keys):
        return {k: p.value if (p := self.get(k)) else None for k in keys}


def gold_features(tape):
    v = tape.values(GOLD)
    price = tape.get("GOLD_SPOT")
    v["gold_inr_10g"] = (
        convert("GOLD", price.value, v["USD/INR"]) if price and v["USD/INR"] else None
    )
    prior = [
        r
        for r in tape.seen["GOLD_MONTHLY"].values()
        if month(r) < tape.at.year * 12 + tape.at.month
    ]
    seasonal = [
        s["return_pct"]
        for s in seasonality(sorted(prior, key=lambda p: p.observed))
        if int(s["period"][-2:]) == tape.at.month
    ]
    v["seasonal_median_pct"] = median(seasonal) if seasonal else None
    v["seasonal_count"] = len(seasonal)
    return v | tape.context("GOLD")


def silver_features(tape):
    v = tape.values(SILVER)
    a, b = tape.get("GOLD_SPOT"), tape.get("SILVER_SPOT")
    v["gold_silver_ratio"] = a.value / b.value if a and b and day(a) == day(b) else None
    v["silver_inr_kg"] = (
        convert("SILVER", b.value, v["USD/INR"]) if b and v["USD/INR"] else None
    )
    supply, demand = tape.get("SUPPLY"), tape.get("DEMAND")
    v["balance_moz"] = (
        supply.value - demand.value
        if supply
        and demand
        and supply.source == demand.source
        and day(supply) == day(demand)
        else None
    )
    return v | tape.context("SILVER")


BUILD = {"GOLD": gold_features, "SILVER": silver_features}


def labels(metal, tape, cutoff, horizon=None):
    # Freeze the first available daily close. Neither revised history nor
    # monthly reference levels are valid future labels for this target.
    first = {}
    closed = holidays("METALS")
    for r in sorted(tape.groups.get(metal + "_SPOT", []), key=lambda x: x.known):
        if r.known <= cutoff and day(r).weekday() < 5 and day(r) not in closed:
            first.setdefault(day(r), r)
    rows = [first[k] for k in sorted(first)]
    gaps = [0]
    for a, b in pairwise(rows):
        gaps.append(gaps[-1] + int(not continuous(a, b, closed)))
    examples = []
    for i, r in enumerate(rows):
        if r.known - r.observed > DAY or (
            i + 1 < len(rows) and r.known >= rows[i + 1].observed
        ):
            continue
        tape.advance(r.known)
        trailing = rows[max(0, i - 20) : i + 1]
        features = BUILD[metal](tape)
        features["close_usd_oz"] = r.value
        features["return_1_pct"] = (
            change(r.value, rows[i - 1].value)
            if i and gaps[i] == gaps[i - 1] and rows[i - 1].known <= r.known
            else None
        )
        features["volatility_pct"] = (
            volatility(trailing) if all(x.known <= r.known for x in trailing) else None
        )
        for h in (horizon,) if horizon else HORIZONS:
            if i + h >= len(rows) or gaps[i + h] != gaps[i]:
                continue
            endpoint = rows[i + h]
            if endpoint.known - endpoint.observed > DAY:
                continue
            examples.append(
                dict(
                    metal=metal,
                    source=r.source,
                    observed_at=r.observed,
                    feature_cutoff=r.known,
                    **features,
                    horizon=h,
                    target_at=endpoint.observed,
                    label_available_at=endpoint.known,
                    realised_return_pct=change(endpoint.value, r.value),
                )
            )
    return examples


def compare(metal, reference, fx, local):
    """Retrospective matching only. Never re-use later FX observations."""
    paired = []
    for r in reference:
        i = bisect_right(fx, r.observed, key=lambda p: p.observed)
        if i and r.observed - fx[i - 1].observed <= 4 * DAY:
            rate = fx[i - 1]
            paired.append((r, rate, convert(metal, r.value, rate.value)))
    output = []
    for name, rows in local.items():
        if not rows:
            continue
        q = rows[-1]
        same = [
            (r, f, v)
            for r, f, v in paired
            if r.observed.astimezone(IST).date() == q.observed.astimezone(IST).date()
        ]
        value = same[-1][2] if same else None
        output.append(
            {
                "name": name,
                "price": q.value,
                "observed": q.observed,
                "reference": value,
                "spread_pct": change(q.value, value) if value else None,
            }
        )
    effect = None
    if len(paired) > 1:
        a, u, old = paired[-2]
        b, v, new = paired[-1]
        effect = {
            "start": a.observed,
            "end": b.observed,
            "metal": convert(metal, b.value - a.value, u.value),
            "fx": convert(metal, b.value, v.value - u.value),
            "net": new - old,
        }
    return {
        "local": output,
        "converted": [(r.observed, v) for r, _, v in paired],
        "rate": paired[-1][1] if paired else None,
        "impact": effect,
    }
