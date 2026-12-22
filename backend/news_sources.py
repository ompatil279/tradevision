"""Allowlisted endpoints only. Outbound article links are never fetched."""

import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

import httpx
from defusedxml import ElementTree
from pydantic import HttpUrl

RSS = {
    "msft": ("Microsoft", "https://news.microsoft.com/feed/"),
    "nvidia": ("Nvidia", "https://nvidianews.nvidia.com/releases.xml"),
    "rbi": ("Reserve Bank of India", "https://www.rbi.org.in/pressreleases_rss.xml"),
    "fed": ("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml"),
    "ecb": ("European Central Bank", "https://www.ecb.europa.eu/rss/press.html"),
    "sec": ("US SEC", "https://www.sec.gov/news/pressreleases.rss"),
    "bse": ("BSE filings", "https://www.bseindia.com/data/xml/announcements.xml"),
}
ENDPOINTS = {k: v[1] for k, v in RSS.items()} | {
    "gdelt": "https://api.gdeltproject.org/api/v2/doc/doc",
    "finnhub": "https://finnhub.io/api/v1/news",
}
IST = ZoneInfo("Asia/Kolkata")


@dataclass(frozen=True)
class Item:
    feed: str
    source: str
    title: str
    url: str
    published: datetime
    excerpt: str = ""
    issuer: str = ""


def plain(text):
    text = unescape(text or "")
    text = re.sub(
        r"<(script|style)\b[^>]*>.*?</\1>", " ", text, flags=re.DOTALL | re.IGNORECASE
    )
    text = re.sub(r"<[^>]*>|[\x00-\x1f\u202a-\u202e\u2066-\u2069]", " ", text)
    return " ".join(text.split())


def canonical(link):
    url = HttpUrl(link)
    if (
        url.username
        or url.password
        or not url.host
        or "." not in url.host
        or "\\" in link
    ):
        raise ValueError("Invalid outbound link")
    parts = urlsplit(str(url))
    params = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith(("utm_", "fbclid", "gclid"))
    ]
    return urlunsplit(parts._replace(query=urlencode(params), fragment=""))


def parse(feed, content):
    if feed in RSS:
        rows = ElementTree.fromstring(content, forbid_dtd=True).findall(".//item")
    else:
        import json

        data = json.loads(content)
        rows = data["articles"] if feed == "gdelt" else data
    if not isinstance(rows, list):
        raise TypeError("Unexpected news response")
    accepted = []
    for node in rows[:150]:
        try:
            issuer = excerpt = ""
            if feed in RSS:
                title = plain(node.findtext("title"))
                link = canonical(node.findtext("link"))
                source = RSS[feed][0]
                raw = node.findtext("pubDate", "").strip()
                published = (
                    datetime.strptime(raw, "%d-%b-%Y %H:%M:%S")
                    if feed == "bse"
                    else parsedate_to_datetime(raw)
                )
                if not published.tzinfo:
                    if feed not in {"bse", "rbi"}:
                        continue
                    published = published.replace(tzinfo=IST)
                excerpt = plain(node.findtext("description"))
                if feed in {"msft", "nvidia"}:
                    issuer = source
                if feed == "bse":
                    issuer = re.sub(r"\s*\(\d+\)$", "", title)
            else:
                link = canonical(node["url"])
                source = urlsplit(link).hostname
                if feed == "gdelt":
                    title = plain(node["title"])
                    published = datetime.strptime(
                        node["seendate"], "%Y%m%dT%H%M%SZ"
                    ).replace(tzinfo=UTC)
                else:
                    title = plain(node["headline"])
                    published = datetime.fromtimestamp(node["datetime"], UTC)
                    excerpt = plain(node.get("summary"))
            if (
                title
                and len(title) <= 512
                and len(link) <= 2048
                and len(source) <= 128
                and published <= datetime.now(UTC)
            ):
                accepted.append(
                    Item(
                        feed,
                        source,
                        title,
                        link,
                        published.astimezone(UTC),
                        excerpt[:1600] if excerpt != title else "",
                        issuer,
                    )
                )
        except (
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
            OverflowError,
            OSError,
        ):
            continue
    if rows and not accepted:
        raise ValueError("No usable items")
    return accepted


def fetch(feed):
    params = {}
    headers = {"User-Agent": "TradeVisionAI/1.0 RSS Reader"}
    if feed == "gdelt":
        params = {
            "query": "(India OR NIFTY OR RBI) (economy OR stocks OR earnings) sourcelang:english",
            "mode": "artlist",
            "format": "json",
            "maxrecords": 50,
            "sort": "DateDesc",
        }
    if feed == "finnhub":
        params = {"category": "general"}
        headers["X-Finnhub-Token"] = os.environ["FINNHUB_API_KEY"]
    with httpx.stream(
        "GET", ENDPOINTS[feed], params=params, headers=headers, timeout=25
    ) as r:
        r.raise_for_status()
        buf = bytearray()
        for chunk in r.iter_bytes(65536):
            buf.extend(chunk)
            if len(buf) > 4_000_000:
                raise ValueError("Oversized response")
    return parse(feed, bytes(buf))
