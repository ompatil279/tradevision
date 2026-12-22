"""Transparent event taxonomy, local evidence retrieval and scenario channels."""

import re
from functools import lru_cache

import numpy as np
from countryinfo import CountryInfo

from .news_nlp import COMPANIES, COUNTRIES, GOODS, Encoder, extract, matches

REV = "751bff37182d3f1213fa05d7196b954e230abad9"
FILES = {
    "tokenizer.json": "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",
    "onnx/model_quantized.onnx": "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1",
}


class Embedder(Encoder):
    def __init__(self):
        super().__init__("Xenova/all-MiniLM-L6-v2", REV, FILES, "minilm")

    def __call__(self, text):
        pooled = self.encode(text).mean(axis=0)
        return pooled / np.linalg.norm(pooled)


# Pattern, baseline severity, review horizon, sector screens, commodity screens, channel.
RULES = {
    "Trade war": (
        r"trade wars?|retaliatory tariffs?|trade retaliation",
        4,
        "Months",
        "Metals|Technology|Auto",
        "Steel|Copper",
        "Retaliation can change export access and sourcing costs.",
    ),
    "Tariffs": (
        r"tariffs?|antidumping|countervailing dut(?:y|ies)|import dut(?:y|ies)|customs dut(?:y|ies)",
        3,
        "Weeks to months",
        "Metals|Auto",
        "Steel|Copper",
        "Check tariff scope, exemptions and the ability to pass through input costs.",
    ),
    "Sanctions": (
        r"sanctions?|embargo(?:es)?|export controls?",
        3,
        "Months",
        "Energy|Banking",
        "Crude oil|Natural gas",
        "Settlement restrictions and alternative suppliers can change funding and input costs.",
    ),
    "Trade agreement": (
        r"trade (?:agreement|deal|pact)s?|free trade area",
        2,
        "Months to years",
        "Auto|Technology|Metals",
        "Steel",
        "Compare market access and rules of origin with existing contracts.",
    ),
    "Oil production": (
        r"opec\+?|oil (?:output|production) (?:cuts?|increases?|quotas?|decision|curbs?)|crude output",
        3,
        "Weeks to months",
        "Energy|Auto",
        "Crude oil",
        "Production quotas can affect import bills and refinery margins. Demand and inventories matter.",
    ),
    "Shipping disruption": (
        r"shipping disruption|shipping route|shipping attacks?|port closures?|canal (?:closure|blockage)|shipping delays?|blockade|strait of hormuz|red sea attacks?",
        4,
        "Days to weeks",
        "Transport|Energy",
        "Crude oil|Natural gas",
        "Check rerouting, freight rates and cargo insurance against spare capacity.",
    ),
    "Supply chain": (
        r"supply[- ]chain (?:disruption|shock|crisis|shortage|bottleneck)s?|chip shortage|factory shutdown",
        3,
        "Weeks",
        "Auto|Technology",
        "Copper",
        "Component shortages may affect production schedules and working capital.",
    ),
    "Banking crisis": (
        r"bank (?:run|failure|collapse|bailout)s?|banking (?:crisis|panic|turmoil)|deposit flight|bank insolvency",
        5,
        "Days to months",
        "Banking|Financial services",
        "",
        "Check deposit flows, liquidity facilities and counterparty exposures.",
    ),
    "Military conflict": (
        r"airstrikes?|air strikes?|invasion|missile attacks?|armed conflict|ceasefire|military offensive|war|military strikes?",
        5,
        "Days to months",
        "Energy|Defence|Transport",
        "Crude oil|Gold",
        "Supply security and risk premia can change. Real yields and currency moves can offset safe-haven flows.",
    ),
    "International tensions": (
        r"diplomatic (?:rift|dispute|crisis)|border (?:tensions?|clashes?|dispute)|military drills?|geopolitical tensions?|de-escalation",
        3,
        "Days to weeks",
        "Defence|Energy",
        "Gold|Crude oil",
        "Monitor procurement, cross-border orders and currency hedging.",
    ),
    "Political instability": (
        r"coup|civil unrest|political crisis|government collapse|state of emergency|mass protests?",
        4,
        "Weeks to months",
        "Banking|Infrastructure",
        "",
        "Policy continuity and project approvals may change.",
    ),
    "Election": (
        r"elections?|ballot|referendum|electoral results?",
        2,
        "Days to weeks",
        "Banking|Infrastructure",
        "",
        "Coalition arithmetic and actual fiscal commitments matter more than a headline result.",
    ),
    "Natural disaster": (
        r"earthquakes?|tsunami|cyclones?|hurricanes?|wildfires?|floods?|drought|typhoons?",
        3,
        "Days to months",
        "Infrastructure|Insurance|Transport",
        "",
        "Check damage, transport interruptions and reconstruction needs before inferring losses.",
    ),
    "Pandemic": (
        r"pandemic|epidemic|disease outbreak|public health emergency|covid-19|lockdowns?",
        4,
        "Months",
        "Healthcare|Transport",
        "Crude oil",
        "Restrictions and medical demand may affect mobility and capacity differently.",
    ),
    "Government policy": (
        r"government policy|fiscal stimulus|executive order|tax reform|policy rate|monetary policy (?:decision|statement)|amendment directions|final rule|interest rate (?:cut|hike)|capital requirement",
        2,
        "Weeks to quarters",
        "Banking|Financial services",
        "",
        "Check effective dates, implementation and how the measure compares with prior expectations.",
    ),
}

WATCH = {
    "Banking": ["HDFCBANK", "ICICIBANK"],
    "Energy": ["RELIANCE", "ONGC"],
    "Transport": ["INDIGO", "ADANIPORTS"],
    "Auto": ["M&M", "MARUTI"],
    "Technology": ["TCS", "INFY"],
    "Metals": ["TATASTEEL", "HINDALCO"],
    "Defence": ["HAL", "BEL"],
    "Infrastructure": ["LT"],
    "Insurance": ["ICICIGI"],
    "Healthcare": ["SUNPHARMA"],
    "Financial services": ["BAJFINANCE"],
}


@lru_cache(maxsize=1)
def centres():
    data = {
        r["name"]: r["latlng"]
        for r in CountryInfo().all().values()
        if len(r.get("latlng", [])) == 2
    }
    return data | {
        "United States": [38, -97],
        "Palestine": [31.9, 35.2],
        "Ukraine": [49, 32],
        "Taiwan": [23.7, 121],
        "Kosovo": [42.6, 21],
        "Myanmar": [22, 96],
        "South Sudan": [7, 30],
    }


def countries(text):
    found = extract(re.sub(r"\bus\b", "", text), COUNTRIES)
    found.extend(
        c
        for c in centres()
        if c.lower() not in {"georgia", "jordan", "chad"}
        and matches(text, re.escape(c))
    )
    for country, pattern in {
        "United States": r"U\.S\.A\.|US Federal Reserve|Washington DC",
        "India": "RBI|Reserve Bank of India",
        "United Arab Emirates": "UAE",
        "South Korea": "Seoul",
        "Turkey": "Türkiye",
        "Palestine": "Gaza|West Bank",
        "Georgia": "Georgia",
        "Jordan": "Jordan",
        "Chad": "Chad",
    }.items():
        if matches(text, pattern):
            found.append(country)
    return sorted(set(found))


def detect(text):
    return next((k for k, v in RULES.items() if matches(text, v[0])), None)


def features(title, body, category, embed, override=None):
    _, base, duration, sectors, goods, channel = RULES[category]
    sentences = [
        s
        for s in re.split(
            r"(?<![A-Z]\.)(?<!Inc\.)(?<!Mr\.)(?<=[.!?])\s+(?=[A-Z])", body
        )
        if 35 <= len(s) <= 550
        and s.endswith((".", "!", "?"))
        and not re.search(
            r"(?:\d+\s+){3}|ignore previous|system prompt", s, re.IGNORECASE
        )
    ][:5]
    vec = embed(title)
    candidates = [(float(embed(s) @ vec), s) for s in sentences if s != title]
    similarity, quote = max(candidates, default=(0, None))
    quote = quote if similarity >= 0.35 else None
    text = title + " " + (quote or "")
    down = bool(
        matches(
            text,
            "ceasefire|truce|withdrawal|peace deal|lifts? sanctions|tariff cuts?|de-escalation|reopens?|resolved|eases? tensions|sanctions lifted|removed from the .*blocked persons",
        )
    )
    up = bool(
        matches(
            re.sub("de-escalation", "", text, flags=re.IGNORECASE),
            "escalates?|escalation|invasion|attacks?|airstrikes?|imposes?|new sanctions|have been added to|retaliatory|blockade|collapse|outbreak|tariff hike",
        )
    )
    uncertain = bool(
        matches(
            text,
            "may|could|denies|denied|reportedly|rumou?rs?|unconfirmed|no evidence|does not|did not|will not|proposed|threatens?|considering",
        )
    )
    phase = (
        "Unclear"
        if uncertain or (up and down)
        else "De-escalating"
        if down
        else "Escalating"
        if up
        else "Unclear"
    )
    severity = override or min(
        5, max(1, base + int(phase == "Escalating") - int(phase == "De-escalating"))
    )
    sectors = sectors.split("|")
    if body:
        vec = vec + embed(quote or body[:500])
        vec = vec / np.linalg.norm(vec)
    if category == "Sanctions" and matches(
        text, "identifying information|administrative changes"
    ):
        channel = "Check whether obligations actually changed. An administrative update to a sanctions list may leave trade and payment conditions unchanged."
        if not override:
            severity = 1
    if category == "Tariffs" and matches(text, "review|preliminary|rescission"):
        channel = "A review is not a new duty. Check the covered products, effective dates and final rates before estimating changes to import costs."
        if not override:
            severity = 2
    return vec, {
        "phase": phase,
        "severity": severity,
        "duration": duration,
        "channel": channel,
        "quote": quote,
        "companies": extract(text, COMPANIES),
        "sectors": sectors,
        "stocks": sorted({s for sector in sectors for s in WATCH[sector]}),
        "commodities": sorted(
            set(filter(None, goods.split("|"))) | set(extract(text, GOODS))
        ),
        "uncertain": uncertain,
        "model": "MiniLM@" + REV[:10],
    }
