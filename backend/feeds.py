"""Network clients are only invoked by explicit local ingestion commands."""

import csv
import os
import time
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal, Protocol
from zoneinfo import ZoneInfo

import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

MINUTES = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "1d": 1440}


class Product(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    exchange: str = Field(min_length=1, max_length=32)
    symbol: str = Field(min_length=1, max_length=64)
    currency: str = Field(pattern="^[A-Z]{3}$")
    kind: Literal["equity", "index", "future", "commodity", "fx", "volatility", "rate"]
    timezone: str
    timeframe: Literal["1m", "5m", "15m", "30m", "1h", "1d"] = "1d"

    @model_validator(mode="after")
    def zone(self):
        ZoneInfo(self.timezone)
        return self


BarAmount = Annotated[Decimal, Field(max_digits=28, decimal_places=10)]


class Candle(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    observed_at: AwareDatetime
    published_at: AwareDatetime
    available_at: AwareDatetime
    open: BarAmount
    high: BarAmount
    low: BarAmount
    close: BarAmount
    volume: Decimal | None = Field(None, ge=0, max_digits=30, decimal_places=6)
    adjusted_close: BarAmount | None = Field(None, gt=0)

    @model_validator(mode="after")
    def quality(self):
        if not (
            0
            < self.low
            <= min(self.open, self.close)
            <= max(self.open, self.close)
            <= self.high
        ):
            raise ValueError("Invalid OHLC bounds")
        if (
            not self.observed_at
            <= self.published_at
            <= self.available_at
            <= datetime.now(UTC)
        ):
            raise ValueError("Invalid or future bar timing")
        return self


class Provider(Protocol):
    name: str
    mode: str
    requires_key: bool

    def history(self, product: Product, start: date, end: date) -> list[Candle]: ...
    def actions(self, product: Product) -> list[dict]: ...


class CSVFeed:
    requires_key = False

    def __init__(
        self, path: Path, name: str, mode: str = "eod", actions: Path | None = None
    ):
        if (
            not name.strip()
            or len(name) > 120
            or name in ("kite", "frankfurter", "treasury")
        ):
            raise ValueError("Provide a unique source name")
        if mode not in {"delayed", "eod", "live", "simulated"}:
            raise ValueError("Unknown feed mode")
        self.path, self.name, self.mode, self.action_file = path, name, mode, actions

    def history(self, product, start, end):
        result = []
        with self.path.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                bar = Candle.model_validate({k: v for k, v in row.items() if v != ""})
                if (
                    start
                    <= bar.observed_at.astimezone(ZoneInfo(product.timezone)).date()
                    <= end
                ):
                    result.append(bar)
        return result

    def actions(self, product):
        if not self.action_file:
            return []
        with self.action_file.open(encoding="utf-8-sig") as f:
            return [
                Action.model_validate(row).model_dump() for row in csv.DictReader(f)
            ]


class Action(BaseModel):
    kind: Literal["split", "dividend"]
    amount: BarAmount = Field(gt=0)
    effective_at: AwareDatetime
    observed_at: AwareDatetime
    published_at: AwareDatetime
    available_at: AwareDatetime

    @model_validator(mode="after")
    def chronology(self):
        if (
            not self.observed_at
            <= self.published_at
            <= self.available_at
            <= datetime.now(UTC)
        ):
            raise ValueError("Invalid action timestamps")
        return self


def request(url, params, headers=None):
    for attempt in range(4):
        try:
            response = httpx.get(url, params=params, headers=headers, timeout=25)
            if response.status_code != 429 and response.status_code < 500:
                response.raise_for_status()
                return response
            if attempt == 3:
                response.raise_for_status()
        except httpx.TransportError:
            if attempt == 3:
                raise
        time.sleep(2**attempt)
    raise RuntimeError("Feed unavailable")


class Kite:
    name = "kite"
    mode = "delayed"
    requires_key = True

    def __init__(self, token: int):
        self.token = token

    def actions(self, product):
        return []

    def history(self, product, start, end):
        if (
            product.exchange not in {"NSE", "BSE"}
            or product.timezone != "Asia/Kolkata"
            or product.kind not in {"index", "equity", "volatility"}
        ):
            raise ValueError("Kite adapter expects Indian cash-session instruments")
        key = os.getenv("KITE_API_KEY")
        access = os.getenv("KITE_ACCESS_TOKEN")
        if not key or not access:
            raise ValueError("Kite credentials required")
        frame = product.timeframe
        interval = (
            "day"
            if frame == "1d"
            else "minute"
            if frame == "1m"
            else str(MINUTES[frame]) + "minute"
        )
        result = []
        while start <= end:
            stop = min(end, start + timedelta(days=365 if frame == "1d" else 28))
            response = request(
                f"https://api.kite.trade/instruments/historical/{self.token}/{interval}",
                {"from": str(start) + " 00:00:00", "to": str(stop) + " 23:59:59"},
                {"X-Kite-Version": "3", "Authorization": f"token {key}:{access}"},
            )
            received = datetime.now(UTC)
            for dt, o, h, l, c, v, *_ in response.json()["data"]["candles"]:
                t = datetime.fromisoformat(dt)
                session_end = t.replace(hour=15, minute=30, second=0)
                close = (
                    session_end
                    if frame == "1d"
                    else min(session_end, t + timedelta(minutes=MINUTES[frame]))
                )
                if close > received:
                    continue
                result.append(
                    Candle(
                        observed_at=close,
                        published_at=received,
                        available_at=received,
                        open=o,
                        high=h,
                        low=l,
                        close=c,
                        volume=v,
                    )
                )
            start = stop + timedelta(days=1)
            if start <= end:
                time.sleep(0.55)
        return result


def reference_rates(feed, start, end):
    """Return dated reference observations, never constructed candles."""
    if feed == "frankfurter":
        records = request(
            "https://api.frankfurter.dev/v2/rates",
            {"base": "USD", "quotes": "INR", "from": str(start), "to": str(end)},
        ).json()
        for r in records:
            if r["base"] != "USD" or r["quote"] != "INR":
                raise ValueError("Unexpected currency pair")
            yield (
                date.fromisoformat(r["date"]),
                "USD/INR",
                Decimal(str(r["rate"])),
                "INR per USD",
                "IN",
            )
    elif feed == "treasury":
        for year in range(start.year, end.year + 1):
            xml = request(
                "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml",
                {"data": "daily_treasury_yield_curve", "field_tdr_date_value": year},
            )
            for row in ET.fromstring(xml.content).findall(".//{*}properties"):
                day = date.fromisoformat(row.findtext("{*}NEW_DATE")[:10])
                if start <= day <= end:
                    for tenor in (2, 5, 10, 30):
                        raw = row.findtext("{*}BC_" + str(tenor) + "YEAR")
                        if raw:
                            yield day, f"US{tenor}Y", Decimal(raw), "percent", "US"
            if year < end.year:
                time.sleep(1)
    else:
        raise ValueError("Unsupported rate provider")
