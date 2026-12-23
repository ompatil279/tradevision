"""Typed bullion inputs. No request-time downloads or synthetic fallbacks."""

import argparse
import csv
import io
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
from openpyxl import load_workbook
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .feeds import request
from .global_data import IST, public, retrieved, store_rows
from .ingest import lock
from .storage import db

METALS = ("GOLD", "SILVER")
UNITS = {"GOLD": "INR/10g", "SILVER": "INR/kg"}
# Display label, native unit, maximum age in calendar days.
SPECS = {
    "CENTRAL_BANK": ("Central bank net gold purchases", "tonnes", 185),
    "ETF_FLOW": ("Gold ETF net flow", "tonnes", 62),
    "GEPUCURRENT": ("Global policy uncertainty", "index", 120),
    "DUTY": ("India gold import duty", "percent", 365),
    "PHYSICAL": ("India physical gold demand", "tonnes", 185),
    "FESTIVAL": ("Festival demand", "tonnes", 185),
    "WEDDING": ("Wedding demand", "tonnes", 185),
    "SOLAR": ("Solar silver demand", "Moz", 550),
    "ELECTRONICS": ("Electronics silver demand", "Moz", 550),
    "EV": ("EV silver demand", "Moz", 550),
    "INDPRO": ("US industrial production", "index", 90),
    "MINING": ("Silver mine production", "Moz", 550),
    "INVENTORY": ("Silver inventories", "Moz", 62),
    "SUPPLY": ("Total silver supply", "Moz", 550),
    "DEMAND": ("Total silver demand", "Moz", 550),
}
BASES = {
    "SPOT": "International spot close",
    "QUOTE": "Indicative international quote",
    "MONTHLY": "International monthly average",
    "INDIA": "Indian spot",
    "MCX": "MCX futures",
    "RETAIL": "Physical retail",
    "FUTURE": "International futures",
}
for metal in METALS:
    for basis, name in BASES.items():
        unit = UNITS[metal] if basis in {"INDIA", "MCX", "RETAIL"} else "USD/troy oz"
        SPECS[f"{metal}_{basis}"] = (name, unit, 70 if basis == "MONTHLY" else 4)


def spot_closes(conn, cutoff):
    """Share only explicitly dated, exact USD daily closes with other modules."""
    t = m.MetalObservation
    return conn.scalars(
        select(t)
        .where(
            t.series.in_([name + "_SPOT" for name in METALS]),
            t.unit == "USD/troy oz",
            t.timing == "exact",
            t.value > 0,
            t.observed_at <= cutoff,
            t.published_at <= cutoff,
            t.available_at <= cutoff,
        )
        .order_by(t.available_at, t.id)
    )


class Input(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )
    series: str
    source: str = Field(min_length=1, max_length=128)
    instrument: str = Field(default="", max_length=128)
    expiry: date | None = None
    unit: str
    value: Decimal = Field(max_digits=28, decimal_places=10)
    observed_at: AwareDatetime
    published_at: AwareDatetime
    available_at: AwareDatetime

    @model_validator(mode="after")
    def check(self):
        if self.series not in SPECS or self.unit != SPECS[self.series][1]:
            raise ValueError("Unknown metal series or incorrect units")
        if not self.observed_at <= self.published_at <= self.available_at <= m.now():
            raise ValueError(
                "Observation, publication and availability must be ordered and historical"
            )
        basis = self.series.split("_")[-1]
        if (basis in {"MCX", "FUTURE"}) != (self.expiry is not None):
            raise ValueError("Expiry is required exclusively for futures")
        if basis in {"INDIA", "MCX", "RETAIL", "FUTURE"} and not self.instrument:
            raise ValueError("Supply contract or location and grade")
        if (
            self.expiry
            and self.observed_at.astimezone(IST if basis == "MCX" else UTC).date()
            > self.expiry
        ):
            raise ValueError("Price after expiry")
        if self.value < 0 and self.series not in {"CENTRAL_BANK", "ETF_FLOW"}:
            raise ValueError("Negative level")
        if (basis in BASES and not self.value) or (
            self.series == "DUTY" and self.value > 100
        ):
            raise ValueError("Invalid price or duty")
        return self


def csv_rows(path):
    with path.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            yield Input.model_validate({k: v for k, v in row.items() if v != ""})


def store(conn, records, timing="exact"):
    rows = list(records)
    if not rows:
        raise ValueError("Empty import")
    lock(conn, "metals")
    table = m.MetalObservation
    versions = {}
    last = {}

    def identity(row):
        return row.series, row.source, row.instrument, row.expiry, row.observed_at

    def remember(row):
        k = identity(row)
        versions[k, row.available_at] = row
        if k not in last or row.available_at > last[k].available_at:
            last[k] = row

    for row in conn.scalars(
        select(table).where(
            table.series.in_({r.series for r in rows}),
            table.source.in_({r.source for r in rows}),
        )
    ):
        remember(row)
    count = 0
    for r in sorted(rows, key=lambda x: x.available_at):
        k = identity(r)
        old = versions.get((k, r.available_at))
        if old:
            if old.value != r.value or old.published_at != r.published_at:
                raise ValueError("Conflicting metal vintage")
            continue
        if timing == "retrieved" and k in last and last[k].value == r.value:
            continue
        conn.add(table(**r.model_dump(), timing=timing))
        remember(r)
        count += 1
    conn.commit()
    return {"received": len(rows), "inserted": count}


def bound(series, source, at, value, publication=None):
    seen = m.now()
    return Input(
        series=series,
        unit=SPECS[series][1],
        source=source,
        observed_at=at,
        published_at=publication or seen,
        available_at=seen,
        value=round(Decimal(str(value)), 10),
    )


def pink_sheet(content):
    book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        rows = iter(book["Monthly Prices"].values)
        for _ in range(4):
            next(rows)
        headers = next(rows)
        units = next(rows)
        columns = {metal: headers.index(metal.title()) for metal in METALS}
        if any(units[i] != "($/troy oz)" for i in columns.values()):
            raise ValueError("Unexpected World Bank units")
        for r in rows:
            if not re.fullmatch(r"\d{4}M\d\d", str(r[0])):
                continue
            period = datetime.strptime(r[0], "%YM%m").replace(tzinfo=UTC)
            for metal, i in columns.items():
                if isinstance(r[i], (int, float)):
                    yield bound(
                        metal + "_MONTHLY", "World Bank Pink Sheet", period, r[i]
                    )
    finally:
        book.close()


def fetch(name):
    if name == "worldbank":
        page = request(
            "https://www.worldbank.org/en/research/commodity-markets", {}
        ).text
        link = re.search(
            r"https://thedocs\.worldbank\.org/en/doc/[A-Za-z0-9-]+/related/CMO-Historical-Data-Monthly\.xlsx",
            page,
        )
        if not link:
            raise ValueError("Monthly workbook link unavailable")
        yield from pink_sheet(request(link.group(), {}).content)
    elif name in METALS:
        symbol = "XAU" if name == "GOLD" else "XAG"
        data = request("https://api.gold-api.com/price/" + symbol, {}).json()
        if data["symbol"] != symbol or data["currency"] != "USD":
            raise ValueError("Wrong currency or instrument")
        stamp = datetime.fromisoformat(data["updatedAt"])
        yield bound(name + "_QUOTE", "Gold API", stamp, data["price"], stamp)
    else:
        content = request(
            "https://fred.stlouisfed.org/graph/fredgraph.csv", {"id": name}
        ).text
        for row in csv.DictReader(io.StringIO(content)):
            if row[name] not in {"", "."}:
                yield bound(
                    name,
                    "FRED",
                    datetime.fromisoformat(row["observation_date"]).replace(tzinfo=UTC),
                    row[name],
                )


def ingest(conn, name):
    if name == "fx":
        data = request("https://api.frankfurter.dev/v2/rate/USD/INR", {}).json()
        if (data["base"], data["quote"]) != ("USD", "INR"):
            raise ValueError("Unexpected FX pair")
        return store_rows(
            conn,
            [
                retrieved(
                    "USD/INR",
                    "frankfurter",
                    date.fromisoformat(data["date"]),
                    data["rate"],
                )
            ],
        )
    if name in {"fed", "bls", "real"}:
        end = m.now().date()
        return store_rows(conn, public(name, end - timedelta(days=120), end))
    return store(conn, fetch(name), "retrieved")


FEEDS = (
    "GOLD",
    "SILVER",
    "fx",
    "worldbank",
    "INDPRO",
    "GEPUCURRENT",
    "fed",
    "bls",
    "real",
)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("feed", choices=["public", "csv", "catalog", *FEEDS])
    p.add_argument("--file", type=Path)
    args = p.parse_args()
    if args.feed == "catalog":
        for key, (label, unit, _) in SPECS.items():
            print(key, label, unit, sep=" | ")
        return
    if args.feed == "csv":
        if not args.file:
            p.error("--file required")
        with Session(db) as conn:
            print(store(conn, csv_rows(args.file)))
        return
    failed = []
    for feed in FEEDS if args.feed == "public" else [args.feed]:
        try:
            with Session(db) as conn:
                print(feed, ingest(conn, feed), flush=True)
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            print(feed, "unavailable", type(exc).__name__, flush=True)
            failed.append(feed)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
