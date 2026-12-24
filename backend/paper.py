"""Deterministic long-only paper fills. No broker integration."""

import itertools
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from math import floor, sqrt
from statistics import correlation, stdev
from typing import Literal

from pydantic import Field, model_validator

from .auth import Input
from .global_data import IST


class Controls(Input):
    risk_pct: float = Field(1, gt=0, le=100)
    daily_pct: float = Field(3, gt=0, le=100)
    drawdown_pct: float = Field(10, gt=0, le=100)
    sector_pct: float = Field(30, gt=0, le=100)
    correlation_pct: float = Field(85, gt=0, le=100)
    volatility_pct: float = Field(60, gt=0, le=1000)
    cost_bp: float = Field(10, ge=0, le=500)
    slip_bp: float = Field(5, ge=0, le=500)
    suspended: bool = False
    automation: int | None = Field(None, gt=0)
    horizon: Literal[1, 3, 5, 21] = 5
    email: bool = False
    telegram: bool = False
    browser: bool = False


class Ticket(Input):
    asset: int = Field(gt=0)
    side: Literal["buy", "sell"]
    kind: Literal["market", "limit", "stop", "target"]
    qty: int = Field(ge=1, le=10000000)
    price: float | None = Field(None, ge=0.01, le=1e9)
    stop: float | None = Field(None, ge=0.01, le=1e9)
    target: float | None = Field(None, ge=0.01, le=1e9)
    note: str = Field("", max_length=500)

    @model_validator(mode="after")
    def valid(self):
        if (self.kind == "market") != (self.price is None):
            raise ValueError("Provide price for non-market orders only")
        if self.side == "buy":
            if self.kind in ("stop", "target") or not self.stop:
                raise ValueError("Long entries require a protective stop")
            if (
                self.price
                and self.stop >= self.price
                or self.target
                and self.target <= (self.price or self.stop)
            ):
                raise ValueError("Check entry bracket")
        elif self.stop or self.target:
            raise ValueError("Bracket is for entries only")
        return self


def money(v):
    return float(Decimal(str(v)).quantize(Decimal(".01"), rounding=ROUND_HALF_UP))


def book(capital, source, frame, at):
    return {
        "capital": money(capital),
        "cash": money(capital),
        "source": source,
        "frame": frame,
        "created": at.isoformat(),
        "controls": Controls().model_dump(),
        "positions": {},
        "orders": [],
        "journal": [],
        "messages": [],
        "rules": [],
        "curve": [],
        "peak": money(capital),
        "start": money(capital),
        "day": "",
        "realised": 0,
        "fees": 0,
        "slippage": 0,
        "cursors": {},
        "used": [],
        "reports": [],
        "blocked": "",
        "daily_lock": False,
    }


def summary(b):
    positions = list(b["positions"].values())
    value = money(sum(p["mark"] * p["qty"] for p in positions))
    equity = money(b["cash"] + value)
    return {
        "equity": equity,
        "unrealised": money(value - sum(p["basis"] for p in positions)),
        "daily": money(equity - b["start"]),
        "drawdown": max(0, 100 * (1 - equity / b["peak"])),
        "performance": 100 * (equity / b["capital"] - 1),
    }


def message(b, kind, text, at, key=None):
    if key and any(e["key"] == key for e in b["messages"]):
        return
    b["messages"].append(
        {
            "id": len(b["messages"]) + 1,
            "key": key,
            "kind": kind,
            "text": text,
            "at": at.isoformat(),
            "channels": [
                k for k in ("email", "telegram", "browser") if b["controls"][k]
            ],
            "delivery": {},
        }
    )


def checkpoint(b, at):
    day = at.astimezone(IST).date().isoformat()
    s = summary(b)
    if day > b["day"]:
        b.update(day=day, start=s["equity"], daily_lock=False)
    b["peak"] = max(b["peak"], s["equity"])
    c = b["controls"]
    if s["equity"] <= b["start"] * (1 - c["daily_pct"] / 100):
        b["daily_lock"] = True
    reason = (
        "Emergency suspension"
        if c["suspended"]
        else "Maximum drawdown"
        if s["drawdown"] + 1e-9 >= c["drawdown_pct"]
        else "Daily loss limit"
        if b["daily_lock"]
        else ""
    )
    if reason and reason != b["blocked"]:
        message(b, "Portfolio risk", reason, at)
    b["blocked"] = reason
    return reason


def returns(prices):
    days = sorted(prices)[-61:]
    return {(a, z): prices[z] / prices[a] - 1 for a, z in itertools.pairwise(days)}


def size(b, asset, sector, entry, stop, histories):
    c = b["controls"]
    if b["blocked"] or c["suspended"]:
        return 0, b["blocked"] or "Emergency suspension"
    if asset in b["positions"]:
        return 0, "Position already open"
    if not 0 < stop < entry:
        return 0, "Stop must be below entry"
    r = returns(histories.get(asset, {}))
    if len(r) < 20:
        return 0, "Need 21 daily closes"
    vol = stdev(r.values()) * sqrt(252) * 100
    if vol > c["volatility_pct"]:
        return 0, "Volatility limit"
    for other in b["positions"]:
        y = returns(histories.get(other, {}))
        dates = sorted(r.keys() & y.keys())
        if len(dates) < 20:
            return 0, "Insufficient common returns"
        x1 = [r[k] for k in dates]
        x2 = [y[k] for k in dates]
        if not stdev(x1) or not stdev(x2):
            return 0, "Undefined correlation"
        if correlation(x1, x2) * 100 >= c["correlation_pct"]:
            return 0, "Correlation limit"
    equity = summary(b)["equity"]
    sector_used = sum(
        p["mark"] * p["qty"] for p in b["positions"].values() if p["sector"] == sector
    )
    fee = c["cost_bp"] / 10000
    unit = entry * (1 + fee)
    loss = unit - money(stop * (1 - c["slip_bp"] / 10000)) * (1 - fee)
    budgets = {
        "Cash": b["cash"] / unit,
        "Sector exposure": (equity * c["sector_pct"] / 100 - sector_used) / unit,
        "Risk per trade": equity * c["risk_pct"] / 100 / max(loss, 0.01),
    }
    limit = min(budgets, key=budgets.get)
    return max(0, floor(budgets[limit])), limit


def submit(b, t, symbol, at, **extra):
    if b["controls"]["suspended"]:
        raise ValueError("Trading suspended")
    key = str(t.asset)
    position = b["positions"].get(key)
    pending = [
        o for o in b["orders"] if o["status"] == "open" and o["asset"] == t.asset
    ]
    if t.side == "buy":
        if position or pending or b["blocked"]:
            raise ValueError(b["blocked"] or "Position or order already active")
    elif not position or t.qty + sum(o["qty"] for o in pending) > position["qty"]:
        raise ValueError("Insufficient unreserved holdings")
    order = dict(
        **t.model_dump(),
        id=len(b["orders"]) + 1,
        symbol=symbol,
        submitted=at.isoformat(),
        status="open",
        **extra,
    )
    b["orders"].append(order)
    return order


def execution(o, bar, slip):
    buy = o["side"] == "buy"
    raw = bar["open"]
    limit = None if o["kind"] == "market" else o["price"]
    if o["kind"] == "stop":
        if bar["low"] > limit:
            return None
        raw = min(raw, limit)
    elif limit:
        if buy and bar["low"] > limit or not buy and bar["high"] < limit:
            return None
        raw = min(raw, limit) if buy else max(raw, limit)
    price = money(raw * (1 + slip / 10000 * (1 if buy else -1)))
    if limit and o["kind"] != "stop":
        price = min(price, limit) if buy else max(price, limit)
    return money(price), raw


def reject(b, o, reason, at):
    o.update(status="rejected", reason=reason, finished=at.isoformat())
    message(b, "Portfolio risk", o["symbol"] + " · " + reason, at)


def process(b, key, bar, history, sector):
    """Bar has a start, a close and the first instant its completed values were known."""
    at = bar["known"]
    c = b["controls"]
    checkpoint(b, bar["start"])
    positions = b["positions"]
    pending = [
        o
        for o in b["orders"]
        if str(o["asset"]) == key
        and o["status"] == "open"
        and datetime.fromisoformat(o["submitted"]) < bar["start"]
    ]
    remaining = floor(bar["volume"] * 0.01)
    if key in positions:
        positions[key]["mark"] = bar["open"]
        checkpoint(b, bar["start"])

    def fill(o):
        nonlocal remaining
        if o.get("expires") and (
            bar["start"] >= datetime.fromisoformat(o.get("valid_until", o["expires"]))
            or bar["end"] > datetime.fromisoformat(o["expires"])
        ):
            reject(b, o, "Prediction expired", at)
            return
        trade = execution(o, bar, c["slip_bp"])
        if not trade:
            return
        price, raw = trade
        qty = o["qty"]
        if price <= 0 or price > bar["high"] or price < bar["low"]:
            return
        if o["side"] == "buy":
            allowed, reason = size(b, key, sector, price, o["stop"], history)
            if o.get("version"):
                qty = min(qty, allowed)
            if qty < 1 or qty > allowed or (o["target"] and price >= o["target"]):
                reject(
                    b, o, reason if qty < 1 or qty > allowed else "Invalid target", at
                )
                return
        if qty > remaining:
            return
        gross = money(qty * price)
        fee = money(gross * c["cost_bp"] / 10000)
        slippage = money(qty * abs(price - raw))
        if o["side"] == "buy":
            basis = money(gross + fee)
            if basis > b["cash"]:
                reject(b, o, "Cash", at)
                return
            b["cash"] = money(b["cash"] - basis)
            positions[key] = {
                "symbol": o["symbol"],
                "qty": qty,
                "entry": price,
                "basis": basis,
                "sector": sector,
                "mark": price,
                "stop": o["stop"],
                "target": o["target"],
                "opened": bar["start"].isoformat(),
                "entry_id": o["id"],
                "expires": o.get("expires"),
            }
        else:
            p = positions.get(key)
            if not p or p["qty"] < qty:
                reject(b, o, "Insufficient holdings", at)
                return
            basis = money(p["basis"] * qty / p["qty"])
            pnl = money(gross - fee - basis)
            b["realised"] = money(b["realised"] + pnl)
            b["cash"] = money(b["cash"] + gross - fee)
            o.update(
                pnl=pnl, entry=p["entry"], opened=p["opened"], entry_id=p["entry_id"]
            )
            p.update(qty=p["qty"] - qty, basis=money(p["basis"] - basis))
            if not p["qty"]:
                del positions[key]
        remaining -= qty
        b["fees"] = money(b["fees"] + fee)
        b["slippage"] = money(b["slippage"] + slippage)
        o.update(
            status="filled",
            qty=qty,
            fill=price,
            fee=fee,
            slippage=slippage,
            bar_start=bar["start"].isoformat(),
            bar_end=bar["end"].isoformat(),
            finished=at.isoformat(),
        )
        message(
            b,
            o["kind"] if o["kind"] in ("stop", "target") else "Fill",
            f"{o['symbol']} · {o['side']} {qty} @ INR {price:.2f}",
            at,
        )
        checkpoint(b, bar["start"])

    if not c["suspended"] and (
        not b.get("resumed") or bar["start"] > datetime.fromisoformat(b["resumed"])
    ):
        for o in pending:
            if o["side"] == "buy":
                fill(o)
        # A scheduled market exit executes at the open, before intrabar extremes.
        for o in pending:
            if o["side"] == "sell" and o["kind"] == "market":
                fill(o)
        p = positions.get(key)
        if p:
            # Protective stop wins ambiguous bars. No target on a touched intrabar limit entry.
            fresh = p["opened"] == bar["start"].isoformat()
            due = p.get("expires") and bar["start"] >= datetime.fromisoformat(
                p["expires"]
            )
            kind = (
                "market"
                if due
                else "stop"
                if bar["low"] <= p["stop"]
                else "target"
                if not fresh and p["target"] and bar["high"] >= p["target"]
                else ""
            )
            if kind:
                for o in b["orders"]:
                    if str(o["asset"]) == key and o["status"] == "open":
                        o.update(
                            status="cancelled",
                            reason="Protective exit",
                            finished=at.isoformat(),
                        )
                exit_order = submit(
                    b,
                    Ticket(
                        asset=int(key),
                        side="sell",
                        kind=kind,
                        qty=p["qty"],
                        price=p.get(kind),
                    ),
                    p["symbol"],
                    at,
                )
                exit_order.update(
                    submitted=b["orders"][p["entry_id"] - 1]["submitted"],
                    protective=True,
                    triggered=at.isoformat(),
                )
                fill(exit_order)
                if exit_order["status"] == "open":
                    exit_order.update(
                        kind="market", reason="Triggered exit waiting for liquidity"
                    )
                    message(b, kind, "Insufficient liquidity · exit pending", at)
            else:
                for o in pending:
                    if o["side"] == "sell" and o["kind"] != "market":
                        fill(o)
                        if (
                            o["kind"] == "stop"
                            and o["status"] == "open"
                            and bar["low"] <= o["price"]
                        ):
                            o.update(
                                kind="market",
                                reason="Triggered stop waiting for liquidity",
                                triggered=at.isoformat(),
                            )
                            message(
                                b, "stop", "Stop triggered · awaiting liquidity", at
                            )
    if key in positions:
        positions[key].update(mark=bar["close"], marked=bar["end"].isoformat())
    checkpoint(b, bar["end"])


def reconcile(b):
    """Verify the marked ledger against finalized fills before persisting state."""
    cash = b["capital"]
    quantities = {}
    fees = slippage = pnl = 0
    for o in b["orders"]:
        if o["status"] != "filled":
            continue
        side = 1 if o["side"] == "buy" else -1
        key = str(o["asset"])
        quantities[key] = quantities.get(key, 0) + side * o["qty"]
        cash = money(cash - side * money(o["fill"] * o["qty"]) - o["fee"])
        fees = money(fees + o["fee"])
        slippage = money(slippage + o["slippage"])
        pnl = money(pnl + o.get("pnl", 0))
    holdings = {k: v["qty"] for k, v in b["positions"].items()}
    basis = sum(v["basis"] for v in b["positions"].values())
    if (
        {k: q for k, q in quantities.items() if q} != holdings
        or (cash, fees, slippage, pnl)
        != (b["cash"], b["fees"], b["slippage"], b["realised"])
        or cash < 0
        or money(cash + basis - b["capital"]) != pnl
    ):
        raise ValueError("Paper ledger failed reconciliation")
