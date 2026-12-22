"""Global source catalogue and explicit imports. No network I/O in report requests."""

import argparse
import csv
import io
import os
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .feeds import reference_rates, request
from .ingest import lock
from .storage import db

IST = ZoneInfo("Asia/Kolkata")
# Label, group, native unit, transformation, freshness horizon in days
CAT = {}


def group(label, unit, change, age, entries):
    for key, name in entries.items():
        CAT[key] = (name, label, unit, change, age)


group(
    "Equities",
    "points",
    "%",
    5,
    {
        "NIFTY": "NIFTY 50",
        "SPX": "S&P 500",
        "NASDAQ": "NASDAQ Composite",
        "DJIA": "Dow Jones",
        "GIFT": "GIFT NIFTY",
        "NIKKEI": "Nikkei 225",
        "HSI": "Hang Seng",
        "SSE": "Shanghai Composite",
        "KOSPI": "KOSPI",
        "FTSE": "FTSE 100",
        "DAX": "DAX",
        "CAC": "CAC 40",
        "STOXX": "EURO STOXX 50",
        "ASX": "ASX 200",
        "TSX": "TSX Composite",
        "IBOV": "Bovespa",
        "JSE": "JSE All Share",
    },
)
group("Currencies", "points", "%", 5, {"DXY": "US Dollar Index"})
group("Currencies", "INR per USD", "%", 5, {"USD/INR": "USD/INR"})
group("Volatility", "points", "pts", 5, {"VIX": "Cboe VIX", "INDIAVIX": "India VIX"})
group(
    "Bonds",
    "percent",
    "bp",
    6,
    {
        **{f"US{x}Y": f"US {x}Y" for x in (2, 5, 10, 30)},
        **{f"REAL{x}Y": f"US real {x}Y" for x in (5, 10, 30)},
    },
)
group("Commodities", "USD/bbl", "%", 5, {"WTI": "WTI crude", "BRENT": "Brent crude"})
group("Commodities", "USD/oz", "%", 5, {"GOLD": "Gold spot", "SILVER": "Silver spot"})
group(
    "Policy",
    "percent",
    "bp",
    120,
    {"REPO": "RBI repo", "FEDLOW": "Fed lower bound", "FEDHIGH": "Fed upper bound"},
)
group("Policy", "percent", "bp", 7, {"EFFR": "Effective fed funds"})
group("Macro", "points", "%", 75, {"USCPI": "US CPI-U", "INCPI": "India CPI"})
group(
    "Macro",
    "percent",
    "pp",
    75,
    {
        "USINF": "US CPI YoY",
        "ININF": "India CPI YoY",
        "UNRATE": "US unemployment",
        "INUR": "India unemployment",
    },
)
group(
    "Macro",
    "percent",
    "pp",
    200,
    {"USGDP": "US real GDP, annualised QoQ", "INGDP": "India real GDP YoY"},
)
group("Macro", "percent", "pp", 730, {"INGDP_A": "India real GDP, annual"})
group(
    "Macro",
    "points",
    "pts",
    75,
    {
        "INPMI": "India manufacturing PMI",
        "USPMI": "US manufacturing PMI",
        "CNPMI": "China manufacturing PMI",
    },
)
group("Liquidity", "USD million", "%", 21, {"WALCL": "Fed total assets"})
group(
    "Liquidity",
    "USD billion",
    "%",
    80,
    {"M2": "US M2"},
)
group("Liquidity", "EUR million", "%", 30, {"ECB": "Eurosystem assets"})
group("Liquidity", "USD billion", "%", 7, {"RRP": "Overnight reverse repo"})
group("Flows", "INR crore", "INR cr", 6, {"FII": "FII net", "DII": "DII net"})


class Observation(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )
    series: str
    source: str = Field(min_length=1, max_length=128)
    observed_at: AwareDatetime
    published_at: AwareDatetime
    available_at: AwareDatetime
    value: Decimal | None = Field(None, max_digits=28, decimal_places=10)
    scheduled_for: AwareDatetime | None = None
    unit: str

    @model_validator(mode="after")
    def validate_input(self):
        if self.series not in CAT or CAT[self.series][2] != self.unit:
            raise ValueError("Unknown series or unexpected unit")
        if not self.observed_at <= self.published_at <= self.available_at <= m.now():
            raise ValueError("Invalid timestamp order")
        if (self.value is None) == (self.scheduled_for is None):
            raise ValueError("Supply a value or scheduled_for")
        if (
            self.value is not None
            and CAT[self.series][3] == "%"
            and self.value <= 0
            and self.series != "RRP"
        ):
            raise ValueError("Nonpositive level")
        if self.scheduled_for and self.scheduled_for <= self.published_at:
            raise ValueError("Schedule must be announced before release")
        return self


def imported(path: Path):
    with path.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            yield (
                Observation.model_validate({k: v for k, v in row.items() if v != ""}),
                "exact",
            )


def retrieved(key, source, day, value):
    instant = m.now()
    return Observation(
        series=key,
        source=source,
        unit=CAT[key][2],
        value=Decimal(str(value)),
        observed_at=datetime.combine(day, time.min, UTC),
        published_at=instant,
        available_at=instant,
    ), "retrieved"


def public(feed, start, end):
    if feed in {"treasury", "frankfurter"}:
        for day, key, value, _, _ in reference_rates(feed, start, end):
            yield retrieved(key, feed, day, value)
    elif feed == "real":
        for year in range(start.year, end.year + 1):
            response = request(
                "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml",
                {
                    "data": "daily_treasury_real_yield_curve",
                    "field_tdr_date_value": year,
                },
            )
            for node in ET.fromstring(response.content).findall(".//{*}properties"):
                day = date.fromisoformat(node.findtext("{*}NEW_DATE")[:10])
                if start <= day <= end:
                    for tenor in (5, 10, 30):
                        raw = node.findtext("{*}TC_" + str(tenor) + "YEAR")
                        if raw:
                            yield retrieved(f"REAL{tenor}Y", "Treasury TIPS", day, raw)
    elif feed == "fed":
        while start <= end:
            stop = min(end, start + timedelta(days=360))
            rows = request(
                "https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json",
                {"startDate": str(start), "endDate": str(stop)},
            ).json()["refRates"]
            for row in rows:
                for key, col in [
                    ("EFFR", "percentRate"),
                    ("FEDLOW", "targetRateFrom"),
                    ("FEDHIGH", "targetRateTo"),
                ]:
                    if row.get(col) is not None:
                        yield retrieved(
                            key,
                            "NY Fed",
                            date.fromisoformat(row["effectiveDate"]),
                            row[col],
                        )
            start = stop + timedelta(days=1)
    elif feed == "bls":
        for code, key in [("CUUR0000SA0", "USCPI"), ("LNS14000000", "UNRATE")]:
            data = request(
                "https://api.bls.gov/publicAPI/v1/timeseries/data/" + code, {}
            ).json()
            if data["status"] != "REQUEST_SUCCEEDED":
                raise ValueError("BLS response unavailable")
            values = {}
            for r in data["Results"]["series"][0]["data"]:
                if r["period"] == "M13" or r["value"] == "-":
                    continue
                day = date(int(r["year"]), int(r["period"][1:]), 1)
                values[day] = Decimal(r["value"])
            for day, value in values.items():
                if not start <= day <= end:
                    continue
                yield retrieved(key, "BLS", day, value)
                previous = values.get(day.replace(year=day.year - 1))
                if key == "USCPI" and previous:
                    yield retrieved(
                        "USINF", "BLS", day, round(100 * (value / previous - 1), 8)
                    )
    elif feed == "worldbank":
        rows = request(
            "https://api.worldbank.org/v2/country/IN/indicator/NY.GDP.MKTP.KD.ZG",
            {"format": "json", "per_page": 100},
        ).json()[1]
        for row in rows:
            day = date(int(row["date"]), 1, 1)
            if start <= day <= end and row["value"] is not None:
                yield retrieved("INGDP_A", "World Bank", day, round(row["value"], 8))
    elif feed == "vix":
        res = request(
            "https://cdn-api.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv",
            {},
        )
        for row in csv.DictReader(io.StringIO(res.content.decode("utf-8-sig"))):
            day = datetime.strptime(row["DATE"], "%m/%d/%Y").date()
            if start <= day <= end:
                yield retrieved("VIX", "Cboe", day, row["CLOSE"])


FRED = {
    "SPX": "SP500",
    "NASDAQ": "NASDAQCOM",
    "DJIA": "DJIA",
    "VIX": "VIXCLS",
    "WALCL": "WALCL",
    "M2": "M2SL",
    "RRP": "RRPONTSYD",
    "ECB": "ECBASSETSW",
    "WTI": "DCOILWTICO",
    "BRENT": "DCOILBRENTEU",
    "USGDP": "A191RL1Q225SBEA",
    "UNRATE": "UNRATE",
    "USCPI": "CPIAUCNS",
    "EFFR": "EFFR",
    "REAL10Y": "DFII10",
    "US10Y": "DGS10",
}


def vintage(key, start, end):
    token = os.getenv("FRED_API_KEY")
    if not token:
        raise ValueError("FRED_API_KEY required")
    offset = 0
    while True:
        params = {
            "api_key": token,
            "series_id": FRED[key],
            "file_type": "json",
            "realtime_start": "1776-07-04",
            "realtime_end": str(m.now().date()),
            "observation_start": str(start),
            "observation_end": str(end),
            "limit": 10000,
            "offset": offset,
        }
        data = request(
            "https://api.stlouisfed.org/fred/series/observations", params
        ).json()
        for row in data["observations"]:
            if row["value"] == ".":
                continue
            observed = date.fromisoformat(row["date"])
            vintage_date = date.fromisoformat(row["realtime_start"])
            # Only a vintage date is provided. Wait through that day in Chicago.
            known = datetime.combine(
                vintage_date + timedelta(days=1), time.min, ZoneInfo("America/Chicago")
            )
            if known > m.now() or vintage_date < observed:
                continue
            yield (
                Observation(
                    series=key,
                    unit=CAT[key][2],
                    source="ALFRED/" + FRED[key],
                    observed_at=datetime.combine(observed, time.min, UTC),
                    published_at=known,
                    available_at=known,
                    value=row["value"],
                ),
                "vintage-day",
            )
        offset += len(data["observations"])
        if not data["observations"] or offset >= data["count"]:
            break


def store_rows(conn, records):
    rows = list(records)
    if not rows:
        raise ValueError("No observations returned")
    lock(conn, "global-import")
    model = m.GlobalObservation
    keys = {x.series for x, _ in rows}
    sources = {x.source for x, _ in rows}
    existing = conn.scalars(
        select(model)
        .where(model.series.in_(keys), model.source.in_(sources))
        .order_by(model.available_at)
    )
    versions = {}
    latest = {}

    def index(row):
        k = (row.series, row.source, row.observed_at)
        versions[k, row.available_at] = row
        if k not in latest or latest[k].available_at < row.available_at:
            latest[k] = row

    for old in existing:
        index(old)
    count = 0
    for obs, timing in sorted(rows, key=lambda r: r[0].available_at):
        k = (obs.series, obs.source, obs.observed_at)
        old = versions.get((k, obs.available_at))
        if old:
            if (old.value, old.scheduled_for, old.published_at) != (
                obs.value,
                obs.scheduled_for,
                obs.published_at,
            ):
                raise ValueError("Conflicting publication")
            continue
        if timing == "retrieved" and k in latest and latest[k].value == obs.value:
            continue
        row = model(**obs.model_dump(), timing=timing)
        index(row)
        conn.add(row)
        count += 1
    conn.commit()
    return {"rows": len(rows), "new": count}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "feed",
        choices=[
            "csv",
            "fred",
            "fed",
            "vix",
            "real",
            "treasury",
            "frankfurter",
            "bls",
            "worldbank",
            "catalog",
        ],
    )
    parser.add_argument("--file", type=Path)
    parser.add_argument("--series", choices=FRED)
    parser.add_argument(
        "--start",
        type=date.fromisoformat,
        default=m.now().date() - timedelta(days=1200),
    )
    parser.add_argument("--end", type=date.fromisoformat, default=m.now().date())
    a = parser.parse_args()
    if a.feed == "catalog":
        for key, (label, _, unit, *_) in CAT.items():
            print(key, label, unit, sep=" | ")
        return
    if a.start > a.end:
        parser.error("Invalid date range")
    if a.feed == "csv" and not a.file:
        parser.error("--file required")
    if a.feed == "fred" and not a.series:
        parser.error("--series required")
    records = (
        imported(a.file)
        if a.feed == "csv"
        else vintage(a.series, a.start, a.end)
        if a.feed == "fred"
        else public(a.feed, a.start, a.end)
    )
    with Session(db) as conn:
        try:
            print(store_rows(conn, records))
        except httpx.HTTPError:
            raise SystemExit(
                "Source request failed. Check entitlement, dates and connection."
            ) from None


if __name__ == "__main__":
    main()
