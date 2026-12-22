"""Local evidence ingestion. Only explicitly dated archives can backdate availability."""

import argparse
import hashlib
import logging
import time
from datetime import UTC, date, datetime
from datetime import time as clock
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .geo_features import RULES, Embedder, centres, countries, detect, features
from .ingest import lock
from .news_sources import canonical, plain
from .storage import db

G = m.GeoSignal
E = m.Event
log = logging.getLogger("geo")
USGS = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/significant_month.geojson"


class Prior(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=500)
    url: str
    available_at: AwareDatetime


class Evidence(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )
    title: str = Field(min_length=1, max_length=512)
    excerpt: str = Field(default="", max_length=1600)
    source: str = Field(min_length=1, max_length=128)
    url: str
    observed_at: AwareDatetime
    published_at: AwareDatetime
    available_at: AwareDatetime
    category: str
    reliability: float = Field(ge=0, le=1)
    countries: list[str] = Field(default_factory=list, max_length=50)
    episode: str | None = Field(None, max_length=100)
    severity: int | None = Field(None, ge=1, le=5)
    expectation: Prior | None = None

    @model_validator(mode="after")
    def validate(self):
        self.url = canonical(self.url)
        if self.category not in RULES or any(
            c not in centres() for c in self.countries
        ):
            raise ValueError("Unknown country or category")
        if not self.observed_at <= self.published_at <= self.available_at <= m.now():
            raise ValueError("Invalid evidence timestamps")
        if self.expectation:
            self.expectation.url = canonical(self.expectation.url)
            if self.expectation.available_at >= self.observed_at:
                raise ValueError("Expectation must predate the event")
        return self


REGISTER = "https://www.federalregister.gov/api/v1/documents.json"


def notices(payload):
    for doc in payload["results"]:
        title = plain(doc["title"])
        abstract = plain(doc.get("abstract"))[:1600]
        category = detect(title + " " + abstract)
        if category not in {"Tariffs", "Sanctions", "Trade agreement", "Trade war"}:
            continue
        stamp = datetime.combine(
            date.fromisoformat(doc["publication_date"]),
            clock.max,
            ZoneInfo("America/New_York"),
        )
        if stamp > m.now():
            continue
        yield Evidence(
            title=title[:512],
            excerpt=abstract,
            source="US Federal Register",
            url=doc["html_url"],
            category=category,
            observed_at=stamp,
            published_at=stamp,
            available_at=stamp,
            reliability=0.95,
            episode=doc["document_number"],
            countries=sorted({"United States", *countries(title + " " + abstract)}),
        )


def quakes(payload):
    seen = m.now()
    for record in payload["features"]:
        p = record["properties"]
        if p["type"] != "earthquake" or p.get("mag") is None:
            continue
        observed = datetime.fromtimestamp(p["time"] / 1000, UTC)
        updated = datetime.fromtimestamp(p["updated"] / 1000, UTC)
        if updated > seen or updated < observed:
            continue
        place = p.get("place") or ""
        regions = countries(place)
        if place.endswith(
            (", CA", ", California", ", Alaska", ", Nevada", ", Hawaii", ", Texas")
        ):
            regions = ["United States"]
        severity = (
            5 if p["mag"] >= 8 else 4 if p["mag"] >= 7 else 3 if p["mag"] >= 6 else 2
        )
        yield Evidence(
            title=p["title"],
            source="USGS",
            url=p["url"],
            observed_at=observed,
            published_at=updated,
            available_at=seen,
            category="Natural disaster",
            countries=regions,
            episode=record["id"],
            severity=severity,
            reliability=0.95,
        )


def insert(conn, ev, embed, origin, article=None):
    fingerprint = hashlib.sha256(
        f"{ev.url}|{ev.title}|{ev.excerpt}|{ev.published_at.astimezone(UTC).isoformat()}".encode()
    ).hexdigest()
    if conn.scalar(select(G.event_id).where(G.fingerprint == fingerprint)):
        return 0
    vec, info = features(ev.title, ev.excerpt, ev.category, embed, ev.severity)
    names = ev.countries or countries(ev.title + " " + (info["quote"] or ""))
    disputed = bool(article and article.intelligence.get("conflicts"))
    confidence = (
        ev.reliability * (0.65 if info["uncertain"] else 1) * (0.5 if disputed else 1)
    )
    episode = origin + ":" + (ev.episode or fingerprint)
    if article:
        episode = f"news:{article.cluster_id or article.id}"
    info.update(
        disputed=disputed,
        url=ev.url,
        countries=names,
        origin=origin,
        reliability=round(confidence, 3),
        expectation=ev.expectation.model_dump(mode="json") if ev.expectation else None,
        excerpt=ev.excerpt,
        base_reliability=ev.reliability,
    )
    row = E(
        source=ev.source,
        observed_at=ev.observed_at,
        published_at=ev.published_at,
        available_at=ev.available_at,
        description=ev.title,
        region=", ".join(names)[:128] or "Unknown",
        severity=str(info["severity"]),
    )
    conn.add(row)
    conn.flush()
    conn.add(
        G(
            event_id=row.id,
            article_id=article.id if article else None,
            fingerprint=fingerprint,
            episode=episode,
            category=ev.category,
            embedding=vec,
            evidence=info,
        )
    )
    return 1


def scan(conn, embed):
    lock(conn, "geo-ingest")
    A = m.Article
    rows = conn.scalars(
        select(A)
        .outerjoin(G, G.article_id == A.id)
        .where(
            G.event_id.is_(None),
            A.intelligence.is_not(None),
            A.published_at.is_not(None),
        )
        .order_by(A.id)
    )
    count = 0
    for a in rows:
        text = a.title + " " + (a.summary or a.excerpt or "")
        category = detect(text)
        if category:
            ev = Evidence(
                title=a.title,
                excerpt=a.excerpt or "",
                source=a.source,
                url=a.url,
                observed_at=a.published_at,
                published_at=a.published_at,
                available_at=a.available_at,
                category=category,
                reliability=a.intelligence["source_reliability"],
            )
            count += insert(conn, ev, embed, "news", a)
    conn.commit()
    return count


def load(conn, records, embed, origin):
    lock(conn, "geo-ingest")
    count = sum(insert(conn, r, embed, origin) for r in records)
    conn.commit()
    return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path)
    parser.add_argument("--usgs", action="store_true")
    parser.add_argument("--register", action="store_true")
    parser.add_argument("--loop", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    embed = Embedder()
    if args.file:
        with Session(db) as conn, args.file.open(encoding="utf-8") as stream:
            rows = (
                Evidence.model_validate_json(line) for line in stream if line.strip()
            )
            log.info("Archive added %d", load(conn, rows, embed, "archive"))
        return
    while True:
        with Session(db) as conn:
            log.info("News added %d", scan(conn, embed))
        sources = []
        if args.usgs:
            sources.append(("usgs", USGS, {}, quakes))
        if args.register:
            sources.extend(
                (
                    "register",
                    REGISTER,
                    {"conditions[term]": term, "per_page": 50, "order": "newest"},
                    notices,
                )
                for term in ("tariffs", "sanctions")
            )
        failed = False
        for name, url, params, parse in sources:
            try:
                response = httpx.get(url, params=params, timeout=30)
                response.raise_for_status()
                with Session(db) as conn:
                    log.info(
                        "%s added %d",
                        name,
                        load(conn, parse(response.json()), embed, name),
                    )
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                log.error("%s unavailable (%s)", name, type(exc).__name__)
                failed = True
        if not args.loop:
            raise SystemExit(int(failed))
        time.sleep(900)


if __name__ == "__main__":
    main()
