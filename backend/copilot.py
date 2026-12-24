"""Local retrieval and constrained, citation-carrying answer generation."""

import re
from collections import defaultdict
from datetime import timedelta
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Response
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select

from . import (
    decision_api,
    equity_api,
    forecast_api,
    geo_api,
    global_api,
    market,
    metal_api,
    news,
    replay_api,
    technical,
)
from . import models as m
from .auth import DB, bearer, resolve
from .copilot_plan import Ask, choose, plan
from .global_data import IST
from .scenarios import SHOCKS, simulate
from .simulation import Strategy

router = APIRouter(prefix="/copilot", tags=["TradeVision Copilot"])


def number(x):
    return "unavailable" if x is None else f"{x:,.3f}".rstrip("0").rstrip(".")


def safe_link(url):
    try:
        u = urlsplit(url or "")
        if (
            u.scheme == "https"
            and u.hostname
            and not u.username
            and not u.password
            and not u.fragment
            and not u.query
        ):
            return url
    except ValueError:
        pass
    return None


class Answer:
    def __init__(self, c, at):
        self.call = c
        self.at = at
        self.conclusion = ""
        self.evidence = []
        self.charts = []
        self.risks = []
        self.alternatives = []
        self.scenario = None
        self.calls = [c.tool]

    def cite(self, kind, text, source, timestamp, url=None):
        self.evidence.append(
            {
                "kind": kind,
                "text": text,
                "source": source,
                "timestamp": timestamp,
                "url": safe_link(url),
            }
        )

    def plot(self, title, points, kind="line"):
        if len(points) > 1:
            self.charts.append(
                {
                    "title": title,
                    "points": [[str(label), float(v)] for label, v in points],
                    "kind": kind,
                }
            )

    def finish(self):
        lead, mode = (
            choose(self.call.tool, [x["kind"] for x in self.evidence])
            if not self.conclusion
            else (0, "offline")
        )
        if not self.conclusion:
            if self.evidence:
                self.conclusion = self.evidence[lead]["text"]
            else:
                self.conclusion = "No eligible records were found for this request."
        return {
            "conclusion": self.conclusion,
            "evidence": self.evidence,
            "charts": self.charts,
            "risks": self.risks or ["Coverage and timestamps limit this assessment."],
            "alternatives": self.alternatives
            or [
                "Try a different instrument or check again after the next verified update."
            ],
            "as_of": self.at,
            "context": self.call,
            "tools": self.calls,
            "engine": mode,
            "scenario": self.scenario,
        }


def historical(conn, asset, now, source=None):
    t = m.HistoricalPrice
    q = (
        select(t)
        .join(m.Asset)
        .join(m.Exchange)
        .join(m.Provider, m.Provider.name == t.source)
        .where(
            m.Exchange.code == "NSE",
            m.Asset.symbol.in_([asset, asset.replace(" ", "")]),
            t.timeframe == "1d",
            t.observed_at <= now,
            t.available_at <= now,
            t.published_at <= now,
            m.Provider.mode.in_(["eod", "live", "delayed"]),
        )
    )
    if source:
        q = q.where(t.source == source)
    return conn.scalar(
        q.order_by(t.observed_at.desc(), t.available_at.desc(), t.id.desc()).limit(1)
    )


def equities(conn, a):
    for asset in a.call.assets:
        row = historical(conn, asset, a.at)
        if not row:
            a.risks.append(f"No eligible NSE daily bars for {asset}.")
            continue
        sel = market.Selection(
            asset_id=row.asset_id, source=row.source, limit=260, as_of=a.at
        )
        data = (
            technical.analysis(conn, sel)
            if a.call.tool == "technical"
            else market.series(conn, sel)
        )
        bars = data["bars"]
        last = bars[-1]
        if data["stale"]:
            a.risks.append(asset + " history is stale.")
        if data["suspected_gaps"]:
            a.risks.append(asset + " has possible missing sessions.")
        unit = "points" if "NIFTY" in asset else data["currency"]
        text = f"{asset} closed at {number(last['close'])} {unit}."
        if len(bars) > 1:
            text += f" Change from preceding observation {100 * (last['close'] / bars[-2]['close'] - 1):+.2f}%."
        a.cite("close", text, row.source, last["observed_at"])
        a.plot(
            asset + " · " + unit,
            [(b["observed_at"].date(), b["close"]) for b in bars[-90:]],
        )
        if data.get("analysis"):
            vals = data["analysis"]["values"]
            for k in ("RSI 14", "MACD", "SMA 20", "SMA 50"):
                if vals.get(k) is not None:
                    a.cite(
                        "indicator",
                        f"{asset} {k} · {number(vals[k])}",
                        row.source,
                        last["observed_at"],
                    )
    a.alternatives.append(
        "Check whether the trend persists across multiple timeframes before interpreting a single close."
    )
    a.risks.append("Raw closes can move mechanically on corporate actions.")


def fundamentals(conn, a):
    universe = equity_api.universe(conn, a.at, "preferred")
    points = []
    for asset in a.call.assets:
        found = next(
            (
                (item, rows)
                for item, rows in universe.values()
                if item["symbol"] == asset and item["exchange"] == "NSE"
            ),
            None,
        )
        if not found:
            a.risks.append(asset + " has no eligible NSE filing.")
            continue
        item, rows = found
        annual = sorted(
            (r for r in rows if r.report == "annual"),
            key=lambda r: (r.period_end, r.available_at),
            reverse=True,
        )
        if not annual:
            a.risks.append(asset + " lacks annual statements.")
            continue
        if item["stale"]:
            a.risks.append(asset + " filing is stale.")
        metrics = item["metrics"]
        fields = {
            "revenue_growth": "Revenue growth",
            "profit_growth": "Profit growth",
            "roe": "ROE",
        }
        stats = [
            f"{label} {number(metrics[key])}%"
            for key, label in fields.items()
            if metrics.get(key) is not None
        ]
        a.cite(
            "filing",
            f"{asset} · {item['scope']} · FY ending {item['fy']}. "
            + (" · ".join(stats) or "Ratios unavailable."),
            annual[0].source,
            annual[0].published_at,
            annual[0].url,
        )
        if metrics.get("profit_growth") is not None:
            points.append((asset, metrics["profit_growth"]))
    a.plot("Annual profit growth · %", points, "bar")
    a.risks.append(
        "Check reporting periods, statement scope and business type before comparing ratios."
    )
    a.alternatives.append(
        "Compare revenue and profit growth separately. Margins may change even when revenue rises."
    )


def metals(conn, a):
    result = metal_api.dashboard(conn, a.at)
    for asset in a.call.assets:
        if asset not in result["metals"]:
            continue
        data = result["metals"][asset]
        options = [s for s in data["series"] if s["basis"] in ("SPOT", "QUOTE")]
        if not options:
            a.risks.append(asset + " has no stored international quote or spot close.")
            continue
        s = max(
            options,
            key=lambda v: (not v["stale"], v["basis"] == "SPOT", v["points"][-1][0]),
        )
        points = s["points"]
        t, v = points[-1]
        text = f"{asset} · {s['basis']} · {number(v)} {s['unit']}."
        if len(points) > 1:
            text += f" Last observed change {100 * (v / points[-2][1] - 1):+.2f}%."
        a.cite("metal price", text, s["name"], t)
        if s["stale"]:
            a.risks.append(asset + " price is stale.")
        a.plot(asset + " · " + s["unit"], [(t.isoformat(), v) for t, v in points[-90:]])
        for d in [
            d
            for d in data["drivers"]
            if d["reading"] and not d["stale"] and d["delta"] is not None
        ][:4]:
            point = d["reading"]
            a.cite(
                "factor",
                f"{d['label']} changed by {number(d['delta'])} {d['unit']} between observations.",
                point.source,
                point.observed,
            )
    a.alternatives.append(
        "Compare currency and real yield moves with industrial or physical demand. These series can move in opposite directions."
    )
    a.risks.append(
        "A move and a contemporaneous headline cannot establish the cause. Factor observation windows may differ."
    )


def world(conn, a):
    report = global_api.report(conn, focus="SPX", mode="stored")
    moves = []
    for r in report["series"]:
        if r["value"] is None:
            continue
        a.cite(
            "global reading",
            f"{r['name']} · {number(r['value'])} {r['unit']} ({r['status']})",
            r["source"],
            r["observed_at"],
        )
        if (
            r["status"] == "current"
            and r["change_unit"] == "%"
            and r["change"] is not None
        ):
            moves.append((r["key"], r["change"]))
    a.plot("Global changes · %", moves, "bar")
    a.risks.append(
        "India premarket cutoff applies. Exchanges close at different times."
    )
    a.alternatives.append(
        "Check whether currencies and yields confirm the equity move."
    )


def headlines(conn, a):
    report = news.intelligence(conn, a.at)
    rows = [
        s
        for s in report["stories"]
        if s["published_at"]
        and s["published_at"] <= a.at
        and s["source_reliability"] >= 0.6
        and (
            not a.call.assets
            or any(
                k in s["assets"] or k.title() in s["assets"] or k in s["title"].upper()
                for k in a.call.assets
            )
        )
    ]
    seen = set()
    for r in rows:
        if r["cluster"] in seen:
            continue
        seen.add(r["cluster"])
        a.cite("headline", r["title"], r["source"], r["published_at"], r["url"])
        if r["conflicts"]:
            a.risks.append("Other reports disagree with a retrieved headline.")
        if len(seen) >= 6:
            break
    if seen:
        a.conclusion = f"Found {len(seen)} distinct covered news events. Headlines are quoted from sources."
    a.risks.append("News coverage is partial. Headlines are untrusted source material.")
    a.alternatives.append(
        "Check issuer filings for confirmation before attributing a price move to news."
    )


def geopolitics(conn, a):
    if not a.call.event_id:
        events = geo_api.overview(conn, a.at)["events"]
        if not events:
            return
        a.call.event_id = events[0]["id"]
    result = geo_api.detail(a.call.event_id, conn, a.at)
    focus = result["event"]
    a.conclusion = f"Event #{focus['id']} · {focus['category']}. {result['eligible']} eligible historical matches."
    a.cite("event", focus["title"], focus["source"], focus["at"], focus.get("url"))
    for other in [match for match in result["matches"] if not match["excluded"]][:3]:
        a.cite(
            "prior event", other["title"], other["source"], other["at"], other["url"]
        )
    chart = []
    for row in result["matrix"]:
        v = row["cells"][7]["raw"]
        if v["median"] is not None:
            a.cite(
                "event study",
                f"{row['asset']} · 7-session median {number(v['median'])}% across {v['n']} windows.",
                row["source"],
                focus["at"],
            )
            chart.append((row["asset"], v["median"]))
    a.plot("Historical 7-session medians · %", chart, "bar")
    a.risks.append(
        "Similarity is based on stored embeddings and event features. Small samples cannot establish a repeatable effect."
    )
    a.alternatives.append(
        "Compare escalation against de-escalation, or specify another event #ID."
    )


def forecasts(conn, a):
    for asset in a.call.assets:
        h = a.call.horizon
        if a.call.tool == "decisions":
            result = decision_api.research(conn, asset, h)
            master = result["agents"][-1]
            a.cite(
                "assessment",
                f"{asset} · {h} sessions · {result['classification']}. {master.analysis}",
                result["version"] or "Decision engine",
                result["as_of"],
            )
            a.risks.extend(master.opposing + master.limitations)
            a.alternatives.extend(master.supporting)
            continue
        rows = forecast_api.forecasts(conn, asset, h, 1)["runs"]
        if not rows:
            a.risks.append(f"No recorded model run for {asset} over {h} sessions.")
            continue
        row = rows[0]
        p = row.get("prediction")
        version = row["model_version"]
        at = row["prediction_timestamp"]
        if not p:
            a.cite(
                "validation",
                f"{asset} · {h} sessions · {row['validation']}",
                version,
                at,
            )
            continue
        snapshot = {
            "summary": row,
            "evidence": {"observed": row["close_at"], "price": p["current_price"]},
        }
        if decision_api.superseded(conn, asset, snapshot, a.at):
            a.cite(
                "validation",
                f"{asset} · forecast withheld because its reference close expired, changed or is unavailable.",
                version,
                at,
            )
            continue
        probs = p["probabilities"]
        a.cite(
            "experimental forecast",
            f"{asset} · {h} trading sessions · experimental expected return {number(p['expected_return'])}% and expected price {number(p['expected_price'])} {row['unit']}.",
            version,
            at,
        )
        a.cite(
            "forecast input",
            f"Reference close {number(p['current_price'])}. Target interval {number(p['interval'][0])} to {number(p['interval'][1])}.",
            row["source"],
            row["close_at"],
        )
        a.plot(asset + " direction · %", list(probs.items()), "bar")
        a.alternatives.extend(f"{asset} · {k} {number(v)}%" for k, v in probs.items())
    a.risks.append(
        "Research only. A trading session can differ from a calendar day. Model intervals can miss."
    )


def replay(conn, a):
    for asset in a.call.assets:
        entry = next(
            (
                r
                for r in replay_api.catalog(conn)
                if r["summary"]["asset"] == asset
                and r["summary"]["horizon"] == a.call.horizon
            ),
            None,
        )
        if not entry:
            continue
        result = replay_api.replay(entry["id"], Strategy(period="holdout"), conn)
        e = result["comparison"]["Ensemble"]
        a.cite(
            "holdout",
            f"{asset} · {entry['summary']['status']} · {e['n']} holdout outcomes. Accuracy {100 * e['accuracy']:.2f}%, RMSE {number(e['rmse'])} pp, Brier {number(e['brier'])}.",
            entry["version"],
            entry["published_at"],
        )
        a.plot(
            "Holdout RMSE · pp",
            [(k, v["rmse"]) for k, v in result["comparison"].items() if "rmse" in v],
            "bar",
        )
        if result["execution_error"]:
            a.risks.append(result["execution_error"])
        else:
            stats = e["strategy"]
            a.cite(
                "strategy",
                f"Net return {number(stats['net_pct'])}%, maximum drawdown {number(stats['max_drawdown_pct'])}%.",
                entry["version"],
                entry["published_at"],
            )
        a.alternatives.append(
            "Compare the ensemble with the historical mean and random walk on identical dates."
        )
    a.risks.append(
        "Reconstructed outcomes do not represent issued forecasts or live performance."
    )


def history(conn, a, yesterday):
    from .metal_data import spot_closes

    v = m.ModelVersion
    q = select(v).where(
        v.source == "tv11",
        v.metrics.op("?")("prediction"),
        v.available_at <= a.at,
        v.published_at <= a.at,
        v.published_at - v.observed_at <= timedelta(hours=96),
    )
    if a.call.assets:
        q = q.where(
            v.name.in_([forecast_api.key(k, a.call.horizon) for k in a.call.assets])
        )
    if yesterday:
        midnight = a.at.astimezone(IST).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        q = q.where(
            v.published_at >= midnight - timedelta(days=1), v.published_at < midnight
        )
    rows = list(conn.scalars(q.order_by(v.published_at.desc()).limit(5)))
    for row in rows:
        r = row.metrics
        asset, h, provider = r["asset"], r["horizon"], r["source"]
        p = r["prediction"]
        a.cite(
            "issued forecast",
            f"{asset} · {h} sessions · expected return {number(p['expected_return'])}% from {number(p['current_price'])}.",
            row.version,
            row.published_at,
        )
        metal = asset in ("GOLD", "SILVER")
        if metal:
            future = [
                (x.observed_at, float(x.value))
                for x in spot_closes(conn, a.at)
                if x.series == asset + "_SPOT"
                and x.source + " · " + x.instrument == provider
                and x.observed_at > row.observed_at
            ]
        else:
            t = m.HistoricalPrice
            future = list(
                conn.execute(
                    select(t.observed_at, t.close)
                    .join(m.Asset)
                    .join(m.Exchange)
                    .join(m.Provider, m.Provider.name == t.source)
                    .where(
                        m.Exchange.code == "NSE",
                        m.Asset.symbol.in_([asset, asset.replace(" ", "")]),
                        m.Provider.mode != "simulated",
                        t.source == provider,
                        t.timeframe == "1d",
                        t.observed_at > row.observed_at,
                        *equity_api.known(t, a.at),
                    )
                    .order_by(t.available_at, t.id)
                )
            )
        daily = {}
        for stamp, value in future:
            day = stamp.astimezone(IST).date() if not metal else stamp.date()
            daily.setdefault(day, (stamp, float(value)))
        end = decision_api.end_of_horizon(asset, row.observed_at, h).date()
        if end not in daily or daily[end][0] <= row.published_at:
            a.risks.append(f"{asset} · no eligible same-source outcome yet.")
            continue
        stamp, value = daily[end]
        actual = 100 * (value / p["current_price"] - 1)
        predicted = max(p["probabilities"], key=p["probabilities"].get)
        observed = (
            "sideways"
            if abs(actual) <= p["sideways"]
            else "bullish"
            if actual > 0
            else "bearish"
        )
        if not a.conclusion:
            status = "matched" if predicted == observed else "missed"
            a.conclusion = f"{asset} · the most probable direction {status} the outcome. Return error was {actual - p['expected_return']:+.2f} percentage points."
        a.cite(
            "outcome",
            f"{asset} · {predicted} was most probable. Observed {observed} ({actual:+.2f}%). Error {actual - p['expected_return']:+.2f} pp.",
            provider,
            stamp,
        )
        a.plot(
            asset + " · return %",
            [("Forecast", p["expected_return"]), ("Actual", actual)],
            "bar",
        )
        for item in (p.get("supporting", []) + p.get("opposing", []))[:3]:
            a.cite(
                "model attribution",
                f"{item['name']} contributed {item['points']:+.3f} pp to the estimate.",
                row.version,
                row.published_at,
            )
    if not rows:
        a.conclusion = "No matching issued forecast was found. I cannot establish a prediction failure."
    a.risks.append(
        "Model contributions explain the estimate, not what caused the realized move. Raw prices may include corporate actions."
    )
    a.alternatives.append(
        "Compare the forecast error with holdout errors and check time-stamped releases around the outcome."
    )


def portfolio(conn, a, credentials):
    owner = resolve(conn, credentials.credentials if credentials else "").owner_id
    virtual = conn.scalar(select(m.PaperBook).filter_by(owner_id=owner))
    if virtual:
        from .paper import summary

        b = virtual.state
        s = summary(b)
        a.cite(
            "private paper account",
            f"Virtual equity INR {s['equity']:,.2f} · drawdown {s['drawdown']:.2f}% · day P&L {s['daily']:+,.2f} · risk block {b['blocked'] or 'none'}.",
            b["source"],
            virtual.available_at,
        )
        marks = []
        for p in b["positions"].values():
            marks.append((p["symbol"], p["qty"] * p["mark"]))
            a.cite(
                "paper mark",
                f"{p['symbol']} · {p['qty']} units at INR {p['mark']} · stop {p['stop']}.",
                b["source"],
                p.get("marked"),
            )
        a.plot("Virtual allocation · INR", marks + [("Cash", b["cash"])], "bar")
        if marks and s["equity"] > 0:
            name, amount = max(marks, key=lambda x: x[1])
            a.alternatives.append(
                f"An isolated hypothetical 10% decline in {name} would cost {10 * amount / s['equity']:.2f}% of marked equity before exits and costs."
            )
        a.risks.append(
            "Virtual marks may be stale. Stop orders can gap or lack liquidity."
        )
    for account in conn.scalars(
        select(m.Portfolio).where(m.Portfolio.owner_id == owner)
    ):
        t = m.PaperTrade
        trades = conn.scalars(
            select(t).where(
                t.owner_id == owner,
                t.portfolio_id == account.id,
                t.available_at <= a.at,
            )
        )
        net = defaultdict(int)
        for trade in trades:
            net[trade.asset_id] += trade.quantity * (1 if trade.side == "buy" else -1)
        exposure = []
        for key, n in net.items():
            if not n:
                continue
            asset = conn.get(m.Asset, key)
            bar = historical(conn, asset.symbol, a.at)
            if (
                n < 0
                or not bar
                or bar.asset_id != key
                or asset.currency != account.currency
                or a.at - bar.observed_at > timedelta(hours=96)
            ):
                a.risks.append(
                    f"{asset.symbol} excluded. Check currency, position and quote freshness."
                )
                continue
            exposure.append((asset.symbol, float(bar.close) * n))
            a.cite(
                "portfolio mark",
                f"{asset.symbol} · {n} units at {number(float(bar.close))} {account.currency}.",
                bar.source,
                bar.observed_at,
            )
        total = sum(v for _, v in exposure) + float(account.cash)
        label = f"Paper portfolio #{account.id}"
        a.cite(
            "private ledger",
            f"{label} · cash {number(float(account.cash))} {account.currency}.",
            label,
            account.observed_at,
        )
        if exposure and total > 0:
            weights = [(k, 100 * v / total) for k, v in exposure]
            largest = max(weights, key=lambda x: x[1])
            a.conclusion = f"{largest[0]} is the largest priced position in {label}, {largest[1]:.1f}% of priced holdings plus cash."
            a.plot(
                label + " · priced allocation %",
                weights + [("Cash", 100 * float(account.cash) / total)],
                "bar",
            )
            a.alternatives.append(
                f"A hypothetical 10% drop in {largest[0]} alone reduces this priced subtotal by {largest[1] / 10:.2f}% if everything else stays flat."
            )
    a.risks.append(
        "Owner-only paper records. Unpriced positions are omitted. This is concentration analysis, not a full portfolio risk model."
    )


def scenario(conn, a):
    c = a.call
    result = simulate(conn, a.at, c.assets[0], c.horizon, c.factor, c.shock, c.sectors)
    a.scenario = result
    target = "Indian sector indices" if c.sectors else c.assets[0]
    a.conclusion = f"Hypothetical {c.factor} shock {result['shock']:+g} {result['unit']} for {target} · {c.horizon} subsequent trading sessions."
    predicted = []
    for key, row in result["results"].items():
        cases = row["cases"]
        phrase = f"{key} · {row['samples']} non-overlapping observations. "
        if cases:
            phrase += f"Base return {cases['Base']:+.2f}%, slope {row['slope']:.3f}, R² {number(row['r2'])}."
            predicted.append((key, cases["Base"]))
            if not c.sectors:
                a.plot(key + " · hypothetical returns %", list(cases.items()), "bar")
                a.alternatives.extend(f"{k} · {v:+.2f}%" for k, v in cases.items())
        else:
            phrase += row["reason"]
        if "range" in row:
            phrase += f" Observed factor range {row['range'][0]:.2f} to {row['range'][1]:.2f}."
        a.cite("scenario fit", phrase, row["source"], row["at"])
    if c.sectors:
        a.plot("Hypothetical sector base returns · %", predicted, "bar")
        a.alternatives.append(
            "Compare sector residual ranges before interpreting the base ranking."
        )
    if not predicted:
        a.conclusion += " Insufficient historical support for numerical scenarios."
    a.risks.append(
        "One-factor linear association, not causation. Cases add the 10th, 50th and 90th historical residual percentiles. They are not forecast guarantees."
    )
    a.risks.append(
        {
            "Global recession": "Proxy is the change in annualised US GDP growth, not a global recession classification.",
            "Gold demand": "Proxy is the change in Indian physical demand.",
            "Geopolitical escalation": "Proxy is the change in the stored geopolitical risk index.",
            "Federal Reserve": "Uses the upper target bound.",
            "Crude oil": "Uses Brent crude.",
        }.get(
            c.factor,
            "Results depend on release timing, sample size and the selected provider.",
        )
    )


TOOLS = {
    "market": equities,
    "technical": equities,
    "fundamentals": fundamentals,
    "global": world,
    "news": headlines,
    "geopolitics": geopolitics,
    "metals": metals,
    "forecast": forecasts,
    "decisions": forecasts,
    "backtesting": replay,
    "scenario": scenario,
}


@router.get("/options")
def options():
    return {
        "assets": forecast_api.ASSETS,
        "shocks": {
            name: {"default": v, "unit": unit} for name, (_, v, unit) in SHOCKS.items()
        },
    }


@router.post("/ask")
def ask(
    body: Ask,
    conn: DB,
    response: Response,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    response.headers["Cache-Control"] = "private, no-store"
    c = plan(body)
    a = Answer(c, m.now())
    if c.tool == "portfolio":
        portfolio(conn, a, credentials)
    elif c.tool == "history":
        history(conn, a, "yesterday" in body.question.lower())
    elif c.tool == "help":
        a.conclusion = "Please specify a supported asset, research topic and optionally 1, 3, 5 or 21 trading sessions."
    else:
        TOOLS[c.tool](conn, a)
        if c.tool in ("market", "metals") and re.search(
            r"\bwhy\b", body.question, re.IGNORECASE
        ):
            a.calls.append("news")
            summary = a.conclusion or (
                a.evidence[0]["text"]
                if a.evidence
                else "No verified price change available."
            )
            headlines(conn, a)
            a.conclusion = summary + " The retrieved records cannot establish a cause."
    return a.finish()
