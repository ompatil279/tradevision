"""Geopolitical risk, evidence drilldown and matched historical windows."""

from collections import defaultdict
from datetime import timedelta
from math import exp

from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime
from sqlalchemy import select

from . import models as m
from .auth import DB
from .geo_features import centres
from .geo_study import BASE, SECTOR, prices, study

G = m.GeoSignal
E = m.Event
DAY = timedelta(days=1)
router = APIRouter(prefix="/geo", tags=["Geopolitical research"])


def cutoff(at):
    now = m.now()
    if at and (at > now or at.year < 1900):
        raise HTTPException(422, "Invalid cutoff")
    return at or now


def known(at):
    # Archive rows attest historical vendor availability. Online capture uses first receipt.
    return E.available_at <= at, E.published_at <= at, E.observed_at <= at


def event(row, signal):
    return dict(
        id=row.id,
        title=row.description,
        source=row.source,
        at=row.observed_at,
        published=row.published_at,
        available=row.available_at,
        episode=signal.episode,
        category=signal.category,
        **signal.evidence,
    )


def latest(events, at):
    chosen = {}
    for item in events:
        if item["available"] <= at and item["at"] > at - 30 * DAY:
            key = item["episode"]
            if key not in chosen or item["published"] > chosen[key]["published"]:
                chosen[key] = item
    return sorted(chosen.values(), key=lambda x: x["at"], reverse=True)


def contribution(item, at):
    multiplier = {"Escalating": 1.3, "De-escalating": 0.55, "Unclear": 1}[item["phase"]]
    return (
        item["severity"]
        / 5
        * item["reliability"]
        * multiplier
        * 2 ** (-(at - item["at"]) / (7 * DAY))
    )


def risk(events, at):
    if not events:
        return None
    # Repeated headlines in one region/day cannot multiply exposure.
    groups = defaultdict(float)
    for item in events:
        key = (item["category"], tuple(sorted(item["countries"])), item["at"].date())
        groups[key] = max(groups[key], contribution(item, at))
    totals = defaultdict(float)
    for (category, _, _), weight in groups.items():
        totals[category] += weight
    concentration_adjusted = sum(s / (1 + s / 2) for s in totals.values())
    return round(100 * (1 - exp(-concentration_adjusted / 5)), 2)


@router.get("/overview")
def overview(conn: DB, as_of: AwareDatetime | None = None):
    at = cutoff(as_of)
    query = (
        select(E, G)
        .join(G)
        .where(*known(at), E.observed_at > at - 60 * DAY)
        .order_by(E.observed_at.desc())
    )
    records = [event(row, signal) for row, signal in conn.execute(query)]
    current = latest(records, at)
    timeline = []
    for day in reversed(range(30)):
        t = at - day * DAY
        rows = latest(records, t)
        timeline.append({"at": t, "score": risk(rows, t), "events": len(rows)})
    groups = defaultdict(list)
    for item in current:
        for name in item["countries"]:
            groups[name].append(item)
    locations = [
        {"name": k, "position": centres().get(k), "score": risk(v, at), "count": len(v)}
        for k, v in groups.items()
    ]
    alerts = [
        e["id"]
        for e in current
        if e["phase"] == "Escalating"
        and e["severity"] >= 3
        and e["reliability"] >= 0.6
        and at - e["at"] <= 3 * DAY
    ]
    return {
        "as_of": at,
        "index": risk(current, at),
        "timeline": timeline,
        "countries": sorted(locations, key=lambda r: -r["score"]),
        "events": current,
        "alerts": alerts,
    }


def similarity(a, b, cosine):
    regions = set(a["countries"]) | set(b["countries"])
    overlap = (
        len(set(a["countries"]) & set(b["countries"])) / len(regions) if regions else 0
    )
    return round(
        0.55 * max(0, min(1, cosine))
        + 0.2 * (a["category"] == b["category"])
        + 0.1 * overlap
        + 0.1 * (1 - abs(a["severity"] - b["severity"]) / 4)
        + 0.05 * (a["phase"] == b["phase"]),
        5,
    )


def analogues(conn, target, signal):
    distance = G.embedding.cosine_distance(signal.embedding)
    stmt = (
        select(E, G, distance.label("distance"))
        .join(G)
        .where(
            *known(target["at"]),
            E.observed_at < target["at"],
            G.episode != signal.episode,
        )
        .order_by(distance, G.event_id)
        .limit(300)
    )
    matches = []
    episodes = set()
    for row, other, gap in conn.execute(stmt):
        if (
            other.episode in episodes
            or row.available_at >= target["at"]
            or other.evidence["model"] != signal.evidence["model"]
        ):
            continue
        candidate = event(row, other)
        cosine = 1 - float(gap)
        score = similarity(target, candidate, cosine)
        if score < 0.60 or cosine < 0.35:
            continue
        episodes.add(other.episode)
        reason = None
        if candidate["category"] != target["category"]:
            reason = "Different category"
        elif {target["phase"], candidate["phase"]} == {"Escalating", "De-escalating"}:
            reason = "Opposite phase"
        elif row.available_at - row.observed_at > DAY:
            reason = "Evidence delayed over 24h"
        elif candidate["reliability"] < 0.5:
            reason = "Weak evidence"
        elif cosine > 0.96 and target["at"] - row.observed_at < 3 * DAY:
            reason = "Possible repeat of selected event"
        matches.append(
            {
                "id": row.id,
                "title": row.description,
                "at": row.observed_at,
                "available": row.available_at,
                "url": candidate["url"],
                "source": row.source,
                "phase": candidate["phase"],
                "category": candidate["category"],
                "countries": candidate["countries"],
                "severity": candidate["severity"],
                "cosine": round(cosine, 4),
                "similarity": score,
                "excluded": reason,
            }
        )
    matches.sort(key=lambda v: -v["similarity"])
    kept = []
    for match in matches:
        if match["excluded"]:
            continue
        if any(
            abs(other["at"] - match["at"]) < 3 * DAY
            and other["countries"] == match["countries"]
            for other in kept
        ):
            match["excluded"] = "Same region within 72h"
        else:
            kept.append(match)
    return matches, kept


@router.get("/events/{event_id}")
def detail(event_id: int, conn: DB, as_of: AwareDatetime | None = None):
    at = cutoff(as_of)
    pair = conn.execute(
        select(E, G).join(G).where(E.id == event_id, *known(at))
    ).first()
    if not pair:
        raise HTTPException(404, "Event unavailable at this cutoff")
    row, signal = pair
    focus = event(row, signal)
    matches, eligible = analogues(conn, focus, signal)
    # Rank only previously visible statements of expectations, never later commentary.
    if not focus["expectation"]:
        distance = G.embedding.cosine_distance(signal.embedding)
        stmt = (
            select(E, G)
            .join(G)
            .where(
                E.available_at < row.observed_at,
                E.observed_at >= row.observed_at - 30 * DAY,
                G.category == signal.category,
                G.episode != signal.episode,
                distance <= 0.35,
                E.description.op("~*")(
                    r"(markets?|analysts?|traders?|economists?|investors?) (expect|anticipate|predict|price in)"
                ),
            )
            .order_by(distance)
            .limit(10)
        )
        for prior, other in conn.execute(stmt):
            if set(focus["countries"]) & set(other.evidence["countries"]):
                focus["expectation"] = {
                    "text": prior.description,
                    "url": other.evidence["url"],
                    "available_at": prior.available_at,
                }
                break
    if eligible:
        closest = eligible[0]
        explanation = f"The closest eligible comparison is #{closest['id']} ({closest['at']:%d %b %Y}). It shares the {focus['category'].lower()} category. The model scored the text {closest['cosine']:.2f} on cosine similarity. Severity was {closest['severity']}/5 versus {focus['severity']}/5 here."
    else:
        explanation = "No prior match meets the timing, similarity and evidence checks. The exposure screen is a hypothesis only."
    keys = list(dict.fromkeys([*BASE, *(SECTOR[k] for k in focus["sectors"])]))
    series = (
        prices(conn, row.observed_at, set(keys) | {"NIFTY 500"}) if eligible else {}
    )
    matrix = study(keys, eligible, series)
    # Realised moves are displayed separately and never enter the historical sample.
    realised = study(keys, [focus], prices(conn, at, set(keys) | {"NIFTY 500"}))
    for hist, actual in zip(matrix, realised, strict=True):
        hist["actual_source"] = actual["source"]
        hist["actual_benchmark"] = actual["benchmark_source"]
        for h, cell in hist["cells"].items():
            results = actual["cells"][h]["results"]
            cell["observed"] = results[0] if results else None
    findings = []
    for entry in matrix:
        cell = entry["cells"][7]["excess"]
        if cell["ci"] and (cell["ci"][0] > 0 or cell["ci"][1] < 0):
            findings.append(
                f"{entry['asset']} median 7-session excess {cell['median']:+.2f} pp across {cell['n']} matched windows."
            )
    return {
        "event": focus,
        "matches": matches,
        "eligible": len(eligible),
        "matrix": matrix,
        "findings": findings,
        "explanation": explanation,
    }
