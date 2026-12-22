"""Scheduled ingestion and point-in-time news analytics."""

import argparse
import hashlib
import logging
import os
import re
import time
from collections import Counter, defaultdict
from datetime import timedelta

from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .auth import DB
from .ingest import lock
from .news_nlp import METHOD, FinBert, analyse, matches, terms
from .news_sources import ENDPOINTS, RSS, fetch
from .storage import db

router = APIRouter(prefix="/news", tags=["News intelligence"])
log = logging.getLogger("news")
A = m.Article
DAY = timedelta(days=1)
UP = r"rise[sd]?|rose|grow[st]?|grew|gains?|jumps?|surges?|increases?|increased|beat[s]?|up|approves?|approved|confirms?|confirmed|raises?|raised"
DOWN = r"falls?|fell|drop[sp]?|dropped|declines?|declined|slumps?|misses|down|rejects?|rejected|denies|denied|cuts?|reduced"
METRICS = {
    "profit",
    "revenue",
    "sales",
    "earnings",
    "dividend",
    "guidance",
    "deal",
    "merger",
    "acquisition",
    "rates",
    "rate",
    "bid",
    "order",
    "eps",
}


def direction(title):
    positive = bool(matches(title, UP))
    negative = bool(matches(title, DOWN))
    if matches(title, "not|never|no"):
        return 0
    return int(positive) - int(negative)


def relation(title, info, other):
    a, b = terms(title), terms(other.title)
    previous = other.intelligence
    overlap = len(a & b) / max(1, len(a | b))
    if info.get("instruments") != previous.get("instruments"):
        return False, False
    if a == b and a:
        return True, False
    common = info["assets"].keys() & previous["assets"].keys()
    same_topic = bool(a & b & METRICS)
    same_company = bool(set(info["companies"]) & set(previous["companies"]))
    if info["companies"] and previous["companies"] and not same_company:
        return False, False
    same = overlap >= 0.55 or (common and same_topic and overlap >= 0.32)
    opposite = direction(title) * direction(other.title) < 0

    def dates(tokens):
        return {t for t in tokens if re.fullmatch(r"q[1-4]|(?:fy)?20\d\d", t)}

    if dates(a) and dates(b) and dates(a) != dates(b):
        return False, False
    return bool(same), bool(
        same and opposite and same_topic and (common or overlap >= 0.6)
    )


def store(conn, items, predict, seen):
    lock(conn, "news-ingest")
    recent = list(
        conn.scalars(
            select(A)
            .where(A.available_at >= seen - 3 * DAY, A.intelligence.is_not(None))
            .order_by(A.id.desc())
        )
    )
    count = 0
    for item in sorted(items, key=lambda x: x.published):
        if item.published > seen:
            continue
        fingerprint = hashlib.sha256(
            f"{item.url}\n{item.title}\n{item.excerpt}".encode()
        ).hexdigest()
        if conn.scalar(select(A.id).where(A.fingerprint == fingerprint)):
            continue
        title = " ".join(item.title.lower().split())
        if any(
            r.source == item.source
            and r.title.lower() == title
            and r.excerpt == item.excerpt
            and abs(item.published - r.observed_at) < DAY
            for r in recent
        ):
            continue
        summary, info = analyse(item, predict)
        cluster = None
        conflicts = []
        for old in recent:
            if abs(old.observed_at - item.published) > 3 * DAY:
                continue
            related, opposite = relation(item.title, info, old)
            if related and cluster is None:
                cluster = old.cluster_id
            if opposite:
                conflicts.append(old.id)
        info["conflicts"] = conflicts
        stamps = {
            "source": item.source,
            "observed_at": item.published,
            "published_at": item.published if info["timing"] == "published" else None,
            "available_at": seen,
        }
        row = A(
            title=item.title,
            url=item.url,
            summary=summary,
            excerpt=item.excerpt,
            fingerprint=fingerprint,
            intelligence=info,
            **stamps,
        )
        conn.add(row)
        conn.flush()
        row.cluster_id = cluster or row.id
        recent.insert(0, row)
        stamps["published_at"] = seen
        conn.add(
            m.Sentiment(article_id=row.id, score=info["score"], method=METHOD, **stamps)
        )
        count += 1
    conn.commit()
    return count


def collect(feeds, predict):
    successes = 0
    for feed in feeds:
        try:
            items = fetch(feed)
            seen = m.now()
            with Session(db) as conn:
                added = store(conn, items, predict, seen)
            log.info("%s received=%d added=%d", feed, len(items), added)
            successes += 1
        except Exception as exc:  # noqa: BLE001 - isolate independent providers
            # Never log remote response bodies, links or credentials.
            log.error("%s failed (%s)", feed, type(exc).__name__)
    return successes


def weight(row, at):
    age = (at - row.observed_at).total_seconds() / 3600
    return (
        row.intelligence["relevance"]
        * row.intelligence["source_reliability"]
        * 2 ** (-age / 24)
    )


def aggregate(rows, at, asset=None):
    # Average within events to stop a heavily syndicated story dominating the tape.
    clusters = defaultdict(list)
    for row in rows:
        info = row.intelligence
        if info["sentiment"] == "Uncertain" and asset is None:
            continue
        score = info["assets"][asset] if asset else info["score"]
        clusters[row.cluster_id].append((score, weight(row, at)))
    total = mass = 0
    for group in clusters.values():
        total += sum(s * w for s, w in group) / len(group)
        mass += sum(w for _, w in group) / len(group)
    return round(total / mass, 4) if mass else None


def report(rows, at):
    buckets = {
        k: defaultdict(list)
        for k in ("companies", "sectors", "commodities", "instruments")
    }
    stories = []
    topics = Counter()
    related = Counter(r.cluster_id for r in rows)
    conflicts = defaultdict(set)
    ids = {r.id for r in rows}
    for r in rows:
        for key in r.intelligence["conflicts"]:
            if key in ids:
                conflicts[r.id].add(key)
                conflicts[key].add(r.id)
    counted = set()
    for row in rows:
        info = row.intelligence
        for k, groups in buckets.items():
            for name in info[k]:
                groups[name].append(row)
        if at - row.observed_at <= DAY:
            for topic in [info["category"], *info["companies"], *info["commodities"]]:
                if (topic, row.cluster_id) not in counted:
                    topics[topic] += 1
                    counted.add((topic, row.cluster_id))
        important = info["impact"] == "High" or (
            info["feed"] in RSS
            and info["category"]
            in {"Policy", "Earnings", "Regulation", "M&A", "Capital action", "Economy"}
        )
        breaking = (
            important
            and info["timing"] == "published"
            and at - row.observed_at <= timedelta(hours=2)
        )
        stories.append(
            {
                **info,
                "id": row.id,
                "title": row.title,
                "source": row.source,
                "url": row.url,
                "summary": row.summary,
                "excerpt": row.excerpt,
                "published_at": row.published_at,
                "observed_at": row.observed_at,
                "available_at": row.available_at,
                "cluster": row.cluster_id,
                "reports": related[row.cluster_id],
                "conflicts": sorted(conflicts[row.id]),
                "important": important,
                "breaking": breaking,
                "decayed_score": round(
                    info["score"]
                    * 2 ** (-(at - row.observed_at).total_seconds() / 86400),
                    4,
                ),
            }
        )
    breakdown = {}
    for k, groups in buckets.items():
        breakdown[k] = [
            {
                "name": name,
                "score": aggregate(group, at, name if k != "sectors" else None),
                "count": len(group),
            }
            for name, group in sorted(groups.items(), key=lambda x: -len(x[1]))
        ]
    history = []
    for i in reversed(range(15)):
        end = at - i * DAY / 2
        sample = [
            r
            for r in rows
            if r.available_at <= end
            and r.ingested_at <= end
            and end - DAY < r.observed_at <= end
        ]
        history.append(
            {"at": end, "score": aggregate(sample, end), "count": len(sample)}
        )
    return dict(
        as_of=at,
        stories=stories,
        trend=history,
        topics=topics.most_common(10),
        events=len(related),
        **breakdown,
    )


@router.get("/intelligence")
def intelligence(conn: DB, as_of: AwareDatetime | None = None):
    """Last 8 days, 500 most recent publications. Future knowledge is excluded."""
    now = m.now()
    if as_of and as_of > now:
        raise HTTPException(422, "Future cutoff")
    at = as_of or now
    rows = list(
        conn.scalars(
            select(A)
            .where(
                A.intelligence.is_not(None),
                A.observed_at > at - 8 * DAY,
                A.observed_at <= at,
                A.available_at <= at,
                A.ingested_at <= at,
            )
            .order_by(A.observed_at.desc(), A.id.desc())
            .limit(500)
        )
    )
    return report(rows, at)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--loop", action="store_true")
    parser.add_argument(
        "--feeds",
        nargs="+",
        choices=ENDPOINTS,
        default=os.getenv("NEWS_FEEDS", "rbi fed ecb").split(),
    )
    args = parser.parse_args()
    if not args.feeds or not set(args.feeds) <= ENDPOINTS.keys():
        parser.error("Unknown or empty feed selection")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    predict = FinBert()
    while True:
        completed = collect(args.feeds, predict)
        if not args.loop:
            raise SystemExit(int(completed != len(args.feeds)))
        time.sleep(max(900, int(os.getenv("NEWS_INTERVAL", "1800"))))


if __name__ == "__main__":
    main()
