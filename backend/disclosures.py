"""Import verified Indian equity disclosures without overwriting older vintages."""

import argparse
import calendar
from datetime import date, datetime, time
from pathlib import Path
from typing import Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    model_validator,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .global_data import IST
from .ingest import ensure, lock
from .storage import db

STATEMENT = {
    "revenue",
    "profit",
    "eps",
    "operating_profit",
    "assets",
    "equity",
    "debt",
    "shares",
    "cfo",
    "capex",
    "fcf",
    "dps",
    "nim",
    "car",
    "gnpa",
    "nnpa",
    "roa",
    "casa",
    "loans",
    "cost_income",
}
FIELDS = {
    "annual": STATEMENT,
    "quarter": STATEMENT,
    "ownership": {"promoter", "pledged", "institutional"},
    "estimate": {"expected_eps"},
    "guidance": {"guidance"},
    "rating": {"previous_rating", "rating", "agency"},
}
TEXT = {"guidance", "previous_rating", "rating", "agency"}


class Filing(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )
    exchange: Literal["NSE", "BSE"] = "NSE"
    symbol: str = Field(pattern=r"^[A-Z0-9&.-]{1,64}$")
    company: str = Field(min_length=1, max_length=256)
    sector: str = Field(min_length=1, max_length=128)
    industry_type: Literal["corporate", "bank", "nbfc"]
    scope: Literal["consolidated", "standalone"]
    period_end: date
    report: str
    source: str = Field(min_length=1, max_length=128)
    url: HttpUrl
    published_at: AwareDatetime
    available_at: AwareDatetime
    facts: dict[str, float | str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_facts(self):
        if (
            self.url.scheme != "https"
            or self.url.username
            or self.url.password
            or len(str(self.url)) > 2048
        ):
            raise ValueError("Use a public HTTPS filing URL")
        if not self.published_at <= self.available_at <= m.now():
            raise ValueError("Invalid publication or availability")
        if self.report not in FIELDS or self.facts.keys() - FIELDS[self.report]:
            raise ValueError("Unknown disclosure field")
        if (
            self.report in {"annual", "quarter", "ownership", "estimate"}
            and self.period_end.day
            != calendar.monthrange(self.period_end.year, self.period_end.month)[1]
        ):
            raise ValueError("Expected period ending on last day of month")
        if (
            self.report != "estimate"
            and self.period_end > self.published_at.astimezone(IST).date()
        ):
            raise ValueError("Result published before period end")
        if self.report == "rating" and self.facts.keys() != FIELDS["rating"]:
            raise ValueError("Rating changes need agency and both ratings")
        for k, v in self.facts.items():
            if k in TEXT:
                if not isinstance(v, str) or not 1 <= len(v) <= 1500:
                    raise ValueError("Invalid narrative")
                continue
            if isinstance(v, str) or abs(v) > 1e14:
                raise ValueError("Expected numeric figure")
            if (
                k in {"promoter", "pledged", "institutional", "gnpa", "nnpa", "casa"}
                and not 0 <= v <= 100
            ):
                raise ValueError("Invalid percentage")
            if (
                k in {"shares", "assets"}
                and v <= 0
                or k in {"capex", "debt", "dps", "loans", "car"}
                and v < 0
            ):
                raise ValueError("Invalid level")
        return self


def store(conn, rows):
    lock(conn, "market-import")
    count = 0
    for f in rows:
        ex = ensure(
            conn,
            m.Exchange,
            {"code": f.exchange},
            {"name": f.exchange, "timezone": "Asia/Kolkata"},
            f.source,
        )
        asset = ensure(
            conn,
            m.Asset,
            {"symbol": f.symbol, "exchange_id": ex.id},
            {"name": f.symbol, "kind": "equity", "currency": "INR"},
            f.source,
        )
        identity = {
            "asset_id": asset.id,
            "report": f.report,
            "period_end": f.period_end,
            "scope": f.scope,
            "available_at": f.available_at,
        }
        details = f.model_dump(
            exclude={
                "symbol",
                "exchange",
                "report",
                "period_end",
                "scope",
                "available_at",
                "url",
            }
        )
        details["url"] = str(f.url)
        old = conn.scalar(select(m.Disclosure).filter_by(**identity))
        if old:
            if any(getattr(old, k) != v for k, v in details.items()):
                raise ValueError(
                    "Conflicting vintage. Supply a distinct revision time."
                )
            continue
        observed = (
            f.published_at
            if f.report == "estimate"
            else datetime.combine(f.period_end, time.min, IST)
        )
        conn.add(m.Disclosure(**identity, **details, observed_at=observed))
        conn.flush()
        count += 1
    conn.commit()
    return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--file", type=Path, default=Path(__file__).with_name("issuer_reports.jsonl")
    )
    args = parser.parse_args()
    with Session(db) as conn, args.file.open(encoding="utf-8") as stream:
        print(
            "Releases inserted",
            store(
                conn,
                (Filing.model_validate_json(line) for line in stream if line.strip()),
            ),
        )


if __name__ == "__main__":
    main()
