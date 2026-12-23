"""Read-only research decisions. No broker, trade or LLM interfaces."""

from datetime import datetime, timedelta
from math import isfinite
from statistics import median

from pydantic import BaseModel, Field

SPECIALISTS = (
    "Market Data",
    "Technical Analysis",
    "Fundamental Analysis",
    "News Sentiment",
    "Geopolitical",
    "Macroeconomic",
    "Institutional Activity",
    "Commodity Intelligence",
)
UP = "Bullish"
DOWN = "Bearish"
FLAT = "Neutral"
UNKNOWN = "Insufficient data"
BLOCK = "No trade"


class Finding(BaseModel):
    agent: str
    timestamp: datetime
    analysis: str
    direction: str = UNKNOWN
    quality: str = "Unavailable"
    uncertainty: str = "High"
    supporting: list[str] = Field(default_factory=list)
    opposing: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    role: str = "Excluded"
    details: dict = Field(default_factory=dict)


def specialist(name, record, now):
    out = Finding(
        agent=name,
        timestamp=now,
        analysis="No eligible observation at the research cutoff.",
    )
    if not record:
        out.limitations = ["Missing, inapplicable or insufficiently reliable input."]
        return out
    out.timestamp = datetime.fromisoformat(record["at"])
    out.sources = record["sources"]
    out.details = record
    if not out.sources or not timedelta(0) <= now - out.timestamp <= timedelta(
        days=record["days"]
    ):
        out.quality = "Rejected"
        out.limitations = ["Outside the source freshness window or missing provenance."]
        return out
    out.analysis = f"{record['field']} = {record['value']:.4g}."
    out.quality = "Observed"
    out.role = "Context"
    if not record["skill"] or record["deviation"] is None:
        out.limitations = [
            "Insufficient independent outcomes or inconsistent direction across development folds."
        ]
        return out
    sign = record["correlations"][0] * record["deviation"]
    out.direction = UP if sign > 0 else DOWN if sign < 0 else FLAT
    out.analysis += f" Deviation from prior 60 sessions {record['deviation']:+.2f} standard deviations."
    out.supporting = [
        "Development rank correlations "
        + ", ".join(f"{v:+.2f}" for v in record["correlations"])
    ]
    if "aligned" in record:
        out.supporting.append(
            f"{record['aligned']} confirmation moves matched the learned sign."
        )
        out.opposing.append(
            f"{record['contrary']} confirmation moves went against the learned sign."
        )
    out.uncertainty = f"Weakest absolute rank correlation {record['skill']:.3f}. Counts {record['samples']}."
    out.limitations = ["Association only. Historical sign stability may not persist."]
    if record["skill"] < 0.1 or abs(record["deviation"]) < 0.25:
        out.limitations.append(
            "Weak association or small departure from history. Context only."
        )
        return out
    out.role = "Independent"
    return out


def independent(findings):
    kept = []
    for item in sorted(
        [x for x in findings if x.role == "Independent"],
        key=lambda x: -x.details["skill"],
    ):
        overlap = next((f for f in kept if f.agent in item.details["overlap"]), None)
        if overlap:
            item.role = "Grouped"
            item.limitations.append(
                f"Shared inputs, correlated history or insufficient overlap with {overlap.agent}."
            )
        else:
            kept.append(item)
    return kept


def quantitative(archive, now, fresh):
    out = Finding(
        agent="Quantitative Prediction",
        timestamp=now,
        analysis="No eligible frozen ensemble forecast.",
    )
    if not archive:
        out.limitations = ["Build a Stage 12 replay with an execution tape."]
        return out
    info = archive["summary"]
    out.sources = [archive["version"]]
    out.details = {"checks": info["checks"]}
    origin = archive.get("evidence", {}).get("forecast")
    if (
        not fresh
        or info["status"] != "Validated"
        or len(info["checks"]) != 10
        or not all(info["checks"].values())
        or not origin
    ):
        out.limitations = [
            "Requires all fixed holdout gates and a fresh forecast from the same frozen fit."
        ]
        return out
    out.timestamp = datetime.fromisoformat(origin["at"])
    p = origin["probabilities"]
    lo, hi = origin["interval"]
    if (
        not timedelta(0) <= now - out.timestamp <= timedelta(hours=96)
        or len(p) != 3
        or not all(0 <= v <= 1 for v in p)
        or abs(sum(p) - 1) > 1e-6
        or not -100 < lo < hi
        or origin["price"] != archive["evidence"]["price"]
        or origin["volatility"] < 0
        or max(origin["band"], origin["volatility"]) >= 100
        or origin["price"] <= 0
        or origin["band"] <= 0
        or not all(
            isfinite(v) for v in [lo, hi, origin["expected"], origin["volatility"]]
        )
    ):
        out.quality = "Rejected"
        out.limitations = ["Inconsistent forecast record."]
        return out
    out.direction = (DOWN, FLAT, UP)[p.index(max(p))]
    out.quality = "Validated replay"
    out.role = "Anchor"
    out.analysis = (
        f"Expected return {origin['expected']:+.2f}% over {info['horizon']} sessions."
    )
    out.supporting = ["All fixed Stage 12 gates passed for this archive."]
    out.opposing = [f"Other directions retain {100 * (1 - max(p)):.1f}% probability."]
    out.uncertainty = f"Target 80% return interval {lo:.2f}% to {hi:.2f}%."
    out.details["forecast"] = origin
    out.limitations = [
        "Historical validation applies to the ensemble, not these illustrative price levels."
    ]
    return out


def similarity(archive, anchor, now):
    out = Finding(
        agent="Historical Similarity",
        timestamp=now,
        analysis="No validated direction to match.",
    )
    if anchor.role != "Anchor":
        out.limitations = ["Requires an eligible forecast."]
        return out
    out.sources = anchor.sources
    tags = archive["evidence"]["regimes"]
    until = None
    moves = []
    for row in archive["rows"]:
        if row["period"] != "holdout" or (until and row["at"] < until):
            continue
        p = row["probabilities"]["Ensemble"]
        if (DOWN, FLAT, UP)[p.index(max(p))] != anchor.direction:
            continue
        if tags[0] != row["regimes"][0] or ("High volatility" in tags) != (
            "High volatility" in row["regimes"]
        ):
            continue
        if datetime.fromisoformat(row["end"]) >= anchor.timestamp:
            continue
        until = row["end"]
        moves.append(row["actual"])
    out.details = {"count": len(moves)}
    out.analysis = f"{len(moves)} non-overlapping holdout cases with matching direction, trend and volatility state."
    out.limitations = [
        "Gross price moves. Entry, stop and exit rules were not backtested."
    ]
    if len(moves) < 10:
        out.limitations.append("Fewer than ten matches.")
        return out
    out.role = "Diagnostic"
    out.quality = "Historical"
    mid = median(moves)
    out.direction = UP if mid > 0 else DOWN if mid < 0 else FLAT
    aligned = sum(
        x > 0
        if anchor.direction == UP
        else x < 0
        if anchor.direction == DOWN
        else abs(x) <= anchor.details["forecast"]["band"]
        for x in moves
    )
    out.details.update(
        median_pct=mid,
        positive_pct=100 * sum(x > 0 for x in moves) / len(moves),
        worst_pct=min(moves),
        best_pct=max(moves),
    )
    out.supporting = [f"{aligned} moves aligned with the direction."]
    out.opposing = [f"{len(moves) - aligned} did not align."]
    out.uncertainty = (
        f"Median {mid:+.2f}%, observed range {min(moves):+.2f}% to {max(moves):+.2f}%."
    )
    return out


def risk(anchor, similar, events, regimes, now):
    out = Finding(
        agent="Risk Management",
        timestamp=now,
        analysis="Review of adverse moves, regime and known releases.",
        role="Safety check",
        sources=anchor.sources + [e["source"] for e in events],
        details={"events": events, "regimes": regimes},
    )
    out.limitations = [
        "Only schedules present in the local archive are covered. Gaps can exceed any stop."
    ]
    if any(e["time"] <= now + timedelta(hours=24) for e in events):
        out.opposing.append("A scheduled release is within 24 hours.")
    if "Crash" in regimes or "Geopolitical crisis" in regimes:
        out.opposing.append("Stress regime active.")
    if anchor.role != "Anchor":
        out.limitations.append(
            "Downside cannot be assessed without a validated interval."
        )
        return out
    f = anchor.details["forecast"]
    lo, hi = f["interval"]
    out.quality = "Derived"
    out.uncertainty = f"Forecast volatility {f['volatility']:.2f}%."
    out.analysis += f" Lower return bound {lo:+.2f}%, upper bound {hi:+.2f}%."
    if anchor.direction != FLAT:
        sign = 1 if anchor.direction == UP else -1
        reward = sign * f["expected"]
        adverse = max(0, -lo if sign == 1 else hi)
        limit = max(f["band"], f["volatility"])
        if reward <= limit or not lo <= f["expected"] <= hi:
            out.opposing.append(
                "Expected move does not justify the risk distance or conflicts with the interval."
            )
        if adverse > 2 * reward:
            out.opposing.append(
                "Adverse interval excursion exceeds twice the expected move."
            )
        if similar.role != "Diagnostic":
            out.opposing.append("Too few comparable outcomes.")
        elif similar.direction != anchor.direction:
            out.opposing.append("Comparable median contradicts the forecast.")
        if max(f["probabilities"]) < 0.5:
            out.opposing.append("Directional probability below half.")
        if not out.opposing:
            out.supporting.append("Expected move exceeds the modeled stop distance.")
            out.details.update(distance=limit, reward=reward)
    out.direction = BLOCK if out.opposing else FLAT
    return out


def levels(anchor, risk_report, similar, h):
    f = anchor.details["forecast"]
    price = f["price"]
    sign = 1 if anchor.direction == UP else -1
    distance = risk_report.details["distance"]
    reward = risk_report.details["reward"]

    def quote(change):
        return round(price * (1 + change / 100), 4)

    lo, hi = f["interval"]
    return {
        "horizon": h,
        "close": price,
        "forecast_range": [quote(lo), quote(hi)],
        "entry": sorted([price, quote(sign * min(f["band"], (reward - distance) / 2))]),
        "exit": sorted([quote(f["expected"]), quote(hi if sign == 1 else lo)]),
        "stop": quote(-sign * distance),
        "reward_per_risk": reward / distance,
        "comparable": similar.details,
        "invalidation": [
            "Price reaches the stop or leaves the forecast range.",
            "A newer close, material release or failed validation supersedes this snapshot.",
            f"The {h}-session horizon expires.",
        ],
    }


def decide(archive, now, events, changed=False, observations=None):
    evidence = archive.get("evidence", {}) if archive else {}
    specialists = [
        specialist(k, evidence.get("agents", observations or {}).get(k), now)
        for k in SPECIALISTS
    ]
    kept = independent(specialists)
    fresh = (
        bool(evidence)
        and not changed
        and specialists[0].quality == "Observed"
        and timedelta(0)
        <= now - datetime.fromisoformat(evidence["observed"])
        <= timedelta(hours=96)
    )
    if not fresh:
        for item in specialists:
            if item.role != "Excluded" and archive:
                item.role = "Excluded"
                item.limitations.append("Snapshot expired or superseded.")
        kept = []
    anchor = quantitative(archive, now, fresh)
    similar = similarity(archive, anchor, now)
    regimes = evidence.get("regimes", []) if fresh else []
    safety = risk(anchor, similar, events, regimes, now)
    agents = [*specialists, anchor, similar, safety]
    master = Finding(
        agent="Master Decision",
        timestamp=now,
        role="Decision",
        quality="Incomplete",
        analysis="No eligible forecast.",
        sources=sorted({s for a in agents for s in a.sources}),
        limitations=["Research and paper trading only. No orders are created."],
        uncertainty=anchor.uncertainty,
    )
    conflicts = []
    setup = None
    if not fresh:
        master.limitations.append("Missing, stale or superseded market snapshot.")
    elif anchor.role != "Anchor":
        master.limitations.extend(anchor.limitations)
    else:
        master.quality = "Reviewed"
        agrees = [a for a in kept if a.direction == anchor.direction]
        conflicts = [a.agent for a in kept if a.direction != anchor.direction]
        master.supporting = [anchor.analysis] + [
            a.agent + " · " + a.analysis for a in agrees
        ]
        master.opposing = [
            *safety.opposing,
            *anchor.opposing,
            safety.analysis,
            safety.uncertainty,
            *similar.opposing,
            *[k + " disagrees with the ensemble." for k in conflicts],
        ]
        if events:
            master.limitations.append(
                "Reassess after scheduled releases in this horizon."
            )
        if not events:
            master.limitations.append(
                "No known release in this window. Calendar coverage may be incomplete."
            )
        if safety.opposing:
            master.direction = BLOCK
        elif anchor.direction == FLAT:
            master.direction = FLAT
        elif conflicts:
            master.direction = BLOCK
        elif not agrees:
            master.limitations.append("No independently supported corroboration.")
        else:
            strong = (
                max(anchor.details["forecast"]["probabilities"]) >= 2 / 3
                and len(agrees) >= 2
                and not events
                and "High volatility" not in regimes
            )
            master.direction = (
                "Strong " + anchor.direction.lower() if strong else anchor.direction
            )
            setup = levels(anchor, safety, similar, archive["summary"]["horizon"])
        master.analysis = f"{len(agrees)} corroborating groups and {len(conflicts)} conflicts. The ensemble supplies direction. Specialists can confirm or veto."
    return {
        "classification": master.direction,
        "agents": [*agents, master],
        "setup": setup,
        "conflicts": conflicts,
        "regimes": regimes,
        "events": events,
        "fresh": fresh,
    }
