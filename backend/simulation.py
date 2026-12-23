"""Daily, fully funded execution against a separate timestamped instrument tape."""

from datetime import date, datetime
from typing import Literal

import numpy as np
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class SessionBar(Strict):
    day: date
    instrument: str = Field(min_length=1)
    open_at: AwareDatetime
    close_at: AwareDatetime
    open: float = Field(gt=0)
    close: float = Field(gt=0)
    prior_volume: int = Field(ge=0)
    lot: int = Field(ge=1)
    member: bool
    known_at: AwareDatetime
    split: float = Field(default=1, gt=0)
    dividend: float = Field(default=0, ge=0)
    contract: str = ""
    old_open: float | None = Field(default=None, gt=0)
    old_volume: int | None = Field(default=None, ge=0)
    buy_tax_bps: float = Field(ge=0)
    sell_tax_bps: float = Field(ge=0)
    charges_bps: float = Field(ge=0)
    brokerage_bps: float = Field(ge=0)
    brokerage_cap: float | None = Field(default=None, ge=0)
    service_tax_pct: float = Field(ge=0)

    @model_validator(mode="after")
    def clocks(self):
        if not self.known_at <= self.open_at < self.close_at:
            raise ValueError("Invalid session or terms unavailable before execution")
        return self


class Strategy(Strict):
    start: date | None = None
    end: date | None = None
    model: str = "Ensemble"
    period: Literal["development", "holdout"] = "development"
    capital: float = Field(default=1000000, ge=1, le=1e12)
    threshold: float = Field(default=0.25, ge=0, le=100)
    confidence: float = Field(default=0.50, ge=0, le=1)
    allocation: float = Field(default=0.8, gt=0, le=1)
    participation: float = Field(default=0.01, gt=0, le=0.25)
    slippage_bps: float = Field(default=5, ge=0, le=500)


def fees(bar, quantity, price, buy, slip):
    turnover = quantity * price
    brokerage = turnover * bar.brokerage_bps / 10000
    if bar.brokerage_cap is not None:
        brokerage = min(bar.brokerage_cap, brokerage)
    charges = turnover * bar.charges_bps / 10000
    return {
        "brokerage": brokerage,
        "charges": charges,
        "tax": turnover * (bar.buy_tax_bps if buy else bar.sell_tax_bps) / 10000
        + (brokerage + charges) * bar.service_tax_pct / 100,
        "slippage": turnover * slip / 10000,
    }


def direction(value, band):
    return 2 if value > band else 0 if value < -band else 1


def choice(row, name):
    if name in row["probabilities"]:
        return int(np.argmax(row["probabilities"][name]))
    return direction(row["returns"][name], row["band"])


def signal(row, s):
    if s.model == "Buy and hold":
        return True
    if row is None:
        return False
    prob = row["probabilities"].get(s.model)
    value = row["returns"].get(s.model)
    return (
        prob is None or (choice(row, s.model) == 2 and prob[2] >= s.confidence)
    ) and (value is None or value > s.threshold)


def performance(curve, trades, initial):
    values = np.array([initial] + [r["equity"] for r in curve])
    changes = np.diff(values) / values[:-1]
    wins = [v for v in trades if v > 0]
    losses = [v for v in trades if v < 0]
    downside = np.sqrt(np.mean(np.minimum(changes, 0) ** 2))
    std = changes.std(ddof=1) if len(changes) > 1 else 0
    annual = (
        (values[-1] / initial) ** (252 / len(changes)) - 1
        if len(changes) >= 252
        else None
    )
    return {
        "net_pct": float(100 * (values[-1] / initial - 1)),
        "cagr_pct": float(100 * annual) if annual is not None else None,
        "max_drawdown_pct": min(r["drawdown"] for r in curve),
        "sharpe": float(changes.mean() * np.sqrt(252) / std) if std > 1e-12 else None,
        "sortino": float(changes.mean() * np.sqrt(252) / downside)
        if downside > 1e-12
        else None,
        "profit_factor": sum(wins) / -sum(losses) if losses else None,
        "win_rate_pct": 100 * len(wins) / len(trades) if trades else None,
        "avg_profit": sum(wins) / len(wins) if wins else None,
        "avg_loss": sum(losses) / len(losses) if losses else None,
        "trades": len(trades),
    }


def size(bar, equity, maximum, s):
    """Round down to an affordable number of lots, including entry costs."""
    low = 0
    high = max(
        0,
        int(
            min(maximum, bar.prior_volume * s.participation, equity / bar.open)
            // bar.lot
        ),
    )
    while low < high:
        middle = (low + high + 1) // 2
        units = middle * bar.lot
        if (
            units * bar.open
            + sum(fees(bar, units, bar.open, True, s.slippage_bps).values())
            <= equity
        ):
            low = middle
        else:
            high = middle - 1
    return low * bar.lot


def simulate(rows, bars, h, s):
    if len(bars) < 2:
        raise ValueError("Need at least two execution sessions")
    # Never use a close to execute at that same close.
    pending = iter(rows)
    current = next(pending, None)
    equity = peak = s.capital
    previous = None
    qty = exit_at = rolls = blocked = 0
    entry = 0.0
    curve = []
    trades = []
    costs = dict.fromkeys(("slippage", "brokerage", "charges", "tax"), 0.0)

    def charge(n, price, buy):
        nonlocal equity
        for k, v in fees(bar, n, price, buy, s.slippage_bps).items():
            costs[k] += v
            equity -= v

    for i, bar in enumerate(bars):
        order = None
        while current and datetime.fromisoformat(current["at"]) < bar.open_at:
            order = current
            current = next(pending, None)
        if order and order.get("day") and order["day"] >= str(bar.day):
            raise ValueError("Execution must be after the signal session")
        last = i == len(bars) - 1
        if previous and (
            bar.open_at <= previous.close_at or bar.instrument != previous.instrument
        ):
            raise ValueError("Overlapping sessions or instrument mismatch")
        used = 0
        if qty:
            roll = bar.contract != previous.contract
            old = bar.old_open if roll else bar.open
            volume = bar.old_volume if roll else bar.prior_volume
            if old is None or volume is None:
                raise ValueError("Missing old contract roll data")
            equity += qty * (bar.dividend - previous.close)
            qty *= bar.split
            equity += qty * old
            if roll or last or not bar.member or i >= exit_at:
                if qty > volume * s.participation:
                    raise ValueError("Insufficient exit liquidity")
                if not roll:
                    used = qty
                charge(qty, old, False)
                if roll and not last and bar.member and i < exit_at:
                    rolls += 1
                    qty = size(bar, equity, qty, s)
                    if qty:
                        charge(qty, bar.open, True)
                else:
                    qty = 0
                if not qty:
                    trades.append(equity - entry)
        hold = s.model == "Buy and hold"
        if (
            not qty
            and not last
            and (hold or i + h < len(bars))
            and bar.member
            and signal(order, s)
        ):
            qty = size(
                bar,
                equity,
                min(
                    equity * s.allocation / bar.open,
                    bar.prior_volume * s.participation - used,
                ),
                s,
            )
            if qty:
                entry = equity
                exit_at = len(bars) if hold else i + h
                charge(qty, bar.open, True)
            else:
                blocked += 1
        equity += qty * (bar.close - bar.open)
        if equity <= 0:
            raise ValueError("Insolvent portfolio")
        peak = max(peak, equity)
        curve.append(
            {
                "day": str(bar.day),
                "equity": equity,
                "drawdown": 100 * (equity / peak - 1),
                "units": qty,
            }
        )
        previous = bar
    monthly = {}
    prior = s.capital
    for point in curve:
        month = point["day"][:7]
        monthly[month] = monthly.get(month, 1) * point["equity"] / prior
        prior = point["equity"]
    return {
        "stats": performance(curve, trades, s.capital),
        "curve": curve,
        "monthly": {k: 100 * (v - 1) for k, v in monthly.items()},
        "costs": costs,
        "rolls": rolls,
        "blocked": blocked,
    }
