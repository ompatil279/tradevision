"""Local, discriminative FinBERT. No instruction interface or generated claims."""

import hashlib
import os
import re
from pathlib import Path

import httpx
import numpy as np

from .news_sources import RSS

REV = "8f269abebfdd9009d7d9b5e96af7e5c6bfe50b20"
METHOD = "Xenova/finbert-int8@" + REV[:10]
FILES = {
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    "onnx/model_quantized.onnx": "56cd19c7068ca5670c326816845bb7d7edda508b68a228697a1460d0e821ce76",
}


def model_files(repo, revision, files, cache):
    root = Path(os.getenv(cache.upper() + "_DIR", "/tmp/" + cache))
    root.mkdir(parents=True, exist_ok=True)
    for name, digest in files.items():
        path = root / Path(name).name
        if not path.exists():
            r = httpx.get(
                f"https://huggingface.co/{repo}/resolve/{revision}/{name}",
                follow_redirects=True,
                timeout=120,
            )
            r.raise_for_status()
            if hashlib.sha256(r.content).hexdigest() != digest:
                raise ValueError("Unexpected model download")
            temp = path.with_suffix(f".{os.getpid()}.tmp")
            temp.write_bytes(r.content)
            temp.replace(path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Model verification failed")
        yield str(path)


class Encoder:
    def __init__(self, repo, revision, files, cache):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        tokens, model = model_files(repo, revision, files, cache)
        self.tokenizer = Tokenizer.from_file(tokens)
        self.tokenizer.enable_truncation(max_length=256)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            model, options, providers=["CPUExecutionProvider"]
        )

    def encode(self, text):
        encoded = self.tokenizer.encode(text)
        data = {
            "input_ids": encoded.ids,
            "attention_mask": encoded.attention_mask,
            "token_type_ids": encoded.type_ids,
        }
        return self.session.run(
            None,
            {
                i.name: np.array([data[i.name]], dtype=np.int64)
                for i in self.session.get_inputs()
            },
        )[0][0]


class FinBert(Encoder):
    def __init__(self):
        super().__init__("Xenova/finbert", REV, FILES, "finbert")

    def __call__(self, text):
        logits = self.encode(text)
        probs = np.exp(logits - logits.max())
        return tuple(map(float, probs / probs.sum()))


COMPANIES = {
    "Reliance Industries": "Reliance Industries|RIL",
    "Tata Consultancy Services": "TCS|Tata Consultancy Services",
    "Infosys": "Infosys|INFY",
    "HDFC Bank": "HDFC Bank|HDFCBANK",
    "ICICI Bank": "ICICI Bank|ICICIBANK",
    "State Bank of India": "SBI|State Bank of India|SBIN",
    "Tata Motors": "Tata Motors|TATAMOTORS",
    "Bharti Airtel": "Airtel|BHARTIARTL",
    "Wipro": "Wipro",
    "Adani Enterprises": "Adani Enterprises",
    "Apple": "Apple|AAPL",
    "Microsoft": "Microsoft|MSFT",
    "Tesla": "Tesla|TSLA",
    "Nvidia": "Nvidia|NVDA",
    "Amazon": "Amazon|AMZN",
    "Alphabet": "Alphabet|Google|GOOGL",
}
COUNTRIES = {
    "India": "India|Indian",
    "United States": r"US|USA|United States|American|U\.S\.",
    "China": "China|Chinese",
    "Japan": "Japan|Japanese",
    "United Kingdom": "UK|Britain|British|United Kingdom",
    "Russia": "Russia|Russian",
    "Germany": "German|Germany",
    "France": "France|French",
    "Israel": "Israel|Israeli",
    "Iran": "Iran|Iranian",
    "Saudi Arabia": "Saudi Arabia|Saudi",
    "Canada": "Canada|Canadian",
    "Australia": "Australia|Australian",
    "Ukraine": "Ukraine|Ukrainian",
    "Pakistan": "Pakistan|Pakistani",
}
SECTORS = {
    "Banking": "banks?|banking|lenders?|credit|repo",
    "Technology": "software|technology|semiconductors?|Infosys|TCS|Wipro|Nvidia|Microsoft|Apple",
    "Energy": "energy|oil|gas|petroleum|power",
    "Automotive": "autos?|automotive|vehicles?|motors|Tesla",
    "Metals": "steel|metals?|gold|silver|copper",
    "Healthcare": "healthcare|pharma|pharmaceuticals?|drugs?",
    "Telecom": "telecom|airtel",
    "Financial services": "funds?|securities|bonds?|investment|mutual|ETF|liquidity|auction",
    "Agriculture": "wheat|rice|agriculture|cotton",
}
GOODS = {
    "Gold": "gold|bullion",
    "Silver": "silver",
    "Crude oil": "crude|oil|brent|WTI",
    "Natural gas": "natural gas|LNG",
    "Copper": "copper",
    "Steel": "steel",
    "Wheat": "wheat",
    "Coal": "coal",
}
EVENTS = {
    "Earnings": "earnings|quarter results|annual results|profit|profits|quarterly results|financial results|revenue|EPS|guidance",
    "M&A": "acquisition|merger|takeover|acquires?|buyout",
    "Capital action": "dividend|buyback|stock split|IPO|rights issue",
    "Policy": "repo|rates?|monetary policy|FOMC|liquidity|central bank",
    "Regulation": "penalt(y|ies)|sanctions?|regulat\\w*|charges|enforcement|licen[cs]e|fine[sd]?",
    "Economy": "GDP|inflation|exports?|CPI|jobs|PMI",
    "Supply shock": "embargo|disruption|shortage|supply cut|OPEC",
}
UNCERTAIN = (
    r"rumou?rs?|unconfirmed|may|might|could|reportedly|speculation|uncertain|alleged"
)


def matches(text, pattern):
    return re.search(r"(?<!\w)(?:" + pattern + r")(?!\w)", text, re.IGNORECASE)


def extract(text, patterns):
    return [name for name, pattern in patterns.items() if matches(text, pattern)]


def terms(text):
    return set(re.findall(r"[a-z0-9]{2,}", text.lower())) - {
        "the",
        "an",
        "a",
        "of",
        "for",
        "in",
        "from",
        "is",
        "to",
        "on",
        "and",
        "as",
        "by",
        "its",
        "at",
        "with",
        "says",
        "after",
        "has",
        "are",
        "was",
    }


def classify(probs, text):
    pos, neg, neutral = probs
    gap = pos - neg
    if matches(text, UNCERTAIN) or max(probs) < 0.55:
        return "Uncertain", 0.0
    if neutral >= max(pos, neg):
        return "Neutral", 0.0
    label = "positive" if gap > 0 else "negative"
    return ("Strong " + label if abs(gap) >= 0.85 else label.capitalize()), round(
        gap, 5
    )


def analyse(item, predict):
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+", item.excerpt)
        if 30 <= len(s.strip()) <= 360
        and s.rstrip().endswith((".", "!", "?"))
        and s.strip() != item.title
        and s.strip()[0].isupper()
        and len(re.findall(r"\b[A-Za-z]{3,}\b", s)) >= 5
        and not re.search(r"(?:\d+\s+){3}|\.\.\.|…|State/UT|[0-9]\s*\(%\)", s)
        and not matches(
            s,
            "ignore (?:all |previous )*instructions|system prompt|execute (?:all )?tools",
        )
    ][:6]

    def rank(s):
        pos, neg, _ = predict(s)
        return (
            len(terms(item.title) & terms(s))
            + abs(pos - neg)
            + bool(extract(s, EVENTS))
        )

    summary = max(sentences, key=rank, default=None)
    evidence = f"{item.title} {item.excerpt}"
    companies = extract(evidence + " " + item.issuer, COMPANIES)
    fund = bool(
        item.issuer and ("ETF" in item.issuer.upper() or matches(item.excerpt, "NAV"))
    )
    instruments = [item.issuer] if fund else []
    if item.issuer and not fund and not extract(item.issuer, COMPANIES):
        companies.append(item.issuer)
    for match in re.finditer(
        r"\b(?:[A-Z][\w&-]+ ){1,4}(?:Ltd|Limited|Inc|Corp|Corporation|PLC|LLC)\b",
        evidence,
    ):
        name = match.group()
        if not any(c.lower() in name.lower() for c in companies):
            companies.append(name)
    sectors = extract(evidence + " " + item.issuer, SECTORS)
    goods = extract(evidence, GOODS)
    events = extract(item.excerpt if item.feed == "bse" else evidence, EVENTS)
    if fund and matches(item.excerpt, "NAV"):
        events = ["Fund NAV"]
    category = (
        events[0]
        if events
        else (
            "Filing"
            if item.feed == "bse"
            else "Announcement"
            if item.feed in RSS
            else "Markets"
        )
    )
    focal = item.title + (
        ". " + (summary or item.excerpt[:350]) if item.excerpt else ""
    )
    probs = predict(focal)
    label, score = classify(probs, focal)
    assets = {}
    clauses = re.split(
        r"(?<=[.!?])\s+|\s+(?:but|while|whereas)\s+|;\s+", evidence, flags=re.IGNORECASE
    )
    for name in companies + goods + instruments:
        pattern = COMPANIES.get(name, GOODS.get(name, re.escape(name)))
        sentence = next((c for c in clauses if matches(c, pattern)), None)
        assets[name] = (
            classify(predict(sentence), sentence)[1]
            if sentence and len(companies + goods) > 1
            else score
        )
    relevance = min(
        1,
        0.2
        + 0.25 * bool(events)
        + 0.25 * bool(assets)
        + 0.15 * bool(sectors)
        + 0.15 * (item.feed in RSS),
    )
    reliability = (
        0.85
        if item.feed in {"msft", "nvidia"}
        else 0.95
        if item.feed in RSS
        else 0.65
        if item.feed == "finnhub"
        else 0.5
    )
    if category == "Fund NAV":
        relevance = 0.25
    impact = relevance * reliability * (0.5 + 0.5 * abs(score))
    return summary, {
        "companies": companies,
        "instruments": instruments,
        "countries": extract(evidence, COUNTRIES),
        "sectors": sectors,
        "commodities": goods,
        "category": category,
        "assets": assets,
        "sentiment": label,
        "score": score,
        "probabilities": dict(
            zip(["positive", "negative", "neutral"], probs, strict=True)
        ),
        "source_reliability": reliability,
        "relevance": round(relevance, 2),
        "impact": "High" if impact >= 0.6 else "Moderate" if impact >= 0.3 else "Low",
        "feed": item.feed,
        "method": METHOD,
        "timing": "indexed" if item.feed == "gdelt" else "published",
    }
