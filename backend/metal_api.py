"""Stored bullion analytics and historical supervised examples."""

from collections import defaultdict
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import AwareDatetime
from sqlalchemy import select

from . import models as m
from .auth import DB
from .geo_api import E, G, cutoff, event, known, latest
from .global_data import CAT
from .metal_data import BASES, METALS, SPECS, UNITS
from .metal_engine import (
    BUILD,
    DAY,
    GOLD,
    SILVER,
    Reading,
    Tape,
    compare,
    day,
    history,
    labels,
    seasonality,
    spec,
    volatility,
)

router = APIRouter(prefix="/metals", tags=["Precious metals"])


def inputs(conn, at, archive=False):
    groups = defaultdict(list)
    for t in (m.MetalObservation, m.GlobalObservation, m.EconomicIndicator):
        q = (
            select(t)
            .where(
                t.observed_at <= at,
                t.available_at <= at,
                t.published_at <= at,
                t.value.is_not(None),
            )
            .order_by(t.id)
        )
        if t != m.MetalObservation:
            q = q.where(t.series.in_(set(GOLD + SILVER + METALS) & CAT.keys()))
        if t == m.EconomicIndicator:
            q = q.where(
                t.series.in_(("USD/INR", "US10Y")),
                t.source.in_(("treasury", "frankfurter")),
            )
        for r in conn.scalars(q):
            key = r.series + "_SPOT" if r.series in METALS else r.series
            if r.unit != (
                CAT[r.series][2] if t != m.MetalObservation else spec(key)[1]
            ):
                continue
            if (key.endswith("_SPOT") or key == "USD/INR") and r.value <= 0:
                continue
            name = " · ".join(
                str(s)
                for s in (
                    r.source,
                    getattr(r, "instrument", None),
                    getattr(r, "expiry", None),
                )
                if s
            )
            groups[key, name].append(
                Reading(
                    r.observed_at,
                    max(r.available_at, r.published_at, r.observed_at),
                    float(r.value),
                    name,
                    getattr(r, "expiry", None),
                )
            )
    query = select(E, G).join(G).where(*known(at))
    a = m.Article
    news = select(a).where(
        a.intelligence.is_not(None), a.available_at <= at, a.observed_at <= at
    )
    if not archive:
        query = query.where(E.observed_at > at - 30 * DAY)
        news = news.where(a.observed_at > at - 7 * DAY)
    events = [event(row, signal) for row, signal in conn.execute(query)]
    articles = list(conn.scalars(news))
    return groups, events, articles


def defaults(groups):
    # Deterministic provider priority independent of future observation counts.
    selected = {}
    for key, rows in sorted(
        groups.items(), key=lambda kv: (min(r.known for r in kv[1]), kv[0])
    ):
        k, s = key
        selected.setdefault(k + ":" + s if k.endswith("_MCX") else k, rows)
    return selected


def ratio(a, b, basis):
    if (
        not a
        or not b
        or day(a) != day(b)
        or (basis == "QUOTE" and abs(a.observed - b.observed) > DAY / 24)
    ):
        return None
    return {
        "value": a.value / b.value,
        "observed": min(a.observed, b.observed),
        "basis": BASES[basis],
        "sources": [a.source, b.source],
    }


@router.get("/dashboard")
def dashboard(conn: DB, as_of: AwareDatetime | None = None):
    at = cutoff(as_of)
    groups, events, articles = inputs(conn, at)
    selected = defaults(groups)
    tape = Tape(selected, events, articles)
    tape.advance(at)
    metals = {}
    for metal, keys in (("GOLD", GOLD), ("SILVER", SILVER)):
        drivers = []
        for key in keys:
            label, unit, _ = spec(key)
            p = tape.get(key, True)
            periods = history(selected.get(key, []))
            drivers.append(
                {
                    "key": key,
                    "label": label,
                    "unit": unit,
                    "reading": p,
                    "delta": periods[-1].value - periods[-2].value
                    if len(periods) > 1
                    else None,
                    "stale": bool(p and not tape.get(key)),
                }
            )
        series = []
        local = {}
        for basis, label in BASES.items():
            key = metal + "_" + basis
            for k, name in sorted(groups):
                if k != key:
                    continue
                rows = history(groups[k, name])
                if basis in ("INDIA", "MCX", "RETAIL"):
                    local[label + " · " + name] = rows
                vol = volatility(rows, basis == "MONTHLY") if basis != "QUOTE" else None
                series.append(
                    {
                        "name": label + " · " + name,
                        "basis": basis,
                        "unit": SPECS[key][1],
                        "points": [(r.observed, r.value) for r in rows],
                        "vol": vol,
                        "stale": at - rows[-1].observed > spec(key)[2] * DAY,
                    }
                )
        ref = (
            "SPOT"
            if tape.get(metal + "_SPOT")
            or (not tape.get(metal + "_QUOTE") and metal + "_SPOT" in selected)
            else "QUOTE"
        )
        price = history(selected.get(metal + "_" + ref, []))
        fx = history(selected.get("USD/INR", []))
        comparison = compare(metal, price, fx, local)
        comparison["stale"] = bool(
            comparison["converted"] and at - comparison["converted"][-1][0] > 4 * DAY
        )
        for row in comparison["local"]:
            row["stale"] = at - row["observed"] > 4 * DAY
        monthly = metal + "_MONTHLY"
        metals[metal] = {
            "series": series,
            "drivers": drivers,
            "features": BUILD[metal](tape),
            "season": seasonality(history(selected.get(monthly, []))),
            "season_source": selected[monthly][0].source
            if monthly in selected
            else None,
            "comparison": comparison,
            "reference": BASES[ref],
            "unit": UNITS[metal],
        }
    ratios = [
        item | {"stale": at - item["observed"] > spec("GOLD_" + b)[2] * DAY}
        for b in ("QUOTE", "SPOT", "MONTHLY")
        if (
            item := ratio(tape.get("GOLD_" + b, True), tape.get("SILVER_" + b, True), b)
        )
    ]
    major = sorted(latest(events, at), key=lambda x: x["severity"], reverse=True)[:6]
    return {"at": at, "metals": metals, "ratios": ratios, "events": major}


@router.get("/dataset")
def dataset(
    conn: DB,
    response: Response,
    metal: Literal["GOLD", "SILVER"] = "GOLD",
    horizon: int = 1,
    as_of: AwareDatetime | None = None,
):
    at = cutoff(as_of)
    if horizon not in (1, 3, 5, 21, 63):
        raise HTTPException(422, "Unknown trading horizon")
    groups, events, articles = inputs(conn, at, True)
    selected = defaults(groups)
    rows = []
    for (k, name), prices in sorted(groups.items()):
        if k == metal + "_SPOT":
            tape = Tape(selected | {k: prices}, events, articles)
            rows.extend(labels(metal, tape, at, horizon))
    response.headers["Content-Disposition"] = (
        f'attachment; filename="{metal}-{horizon}d.json"'
    )
    return {
        "as_of": at,
        "metal": metal,
        "horizon": horizon,
        "unit": "USD/troy oz",
        "target": "realised_return_pct",
        "rows": rows,
        "notice": None
        if rows
        else "Insufficient consecutive daily spot closes with timely availability.",
    }
