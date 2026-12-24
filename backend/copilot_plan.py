"""Bounded conversational planner. User text is never forwarded to inference."""

import json
import os
import re
from typing import Literal
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .forecast_api import ASSETS, HORIZONS
from .scenarios import SHOCKS

Tool = Literal[
    "market",
    "technical",
    "fundamentals",
    "global",
    "news",
    "geopolitics",
    "metals",
    "forecast",
    "decisions",
    "backtesting",
    "history",
    "portfolio",
    "scenario",
    "help",
]


class Context(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    assets: list[str] = Field(default_factory=list, max_length=9)
    horizon: int = 1
    tool: Tool = "help"
    event_id: int | None = Field(default=None, ge=1, le=2147483647)
    factor: str | None = None
    shock: float | None = Field(default=None, ge=-1e7, le=1e7)
    sectors: bool = False

    @model_validator(mode="after")
    def supported(self):
        if (
            not set(self.assets) <= set(ASSETS)
            or self.horizon not in HORIZONS
            or self.factor
            and self.factor not in SHOCKS
        ):
            raise ValueError("Unsupported tool parameter")
        return self


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=750)
    context: Context = Field(default_factory=Context)
    simulation: Context | None = None


ALIASES = {
    "BANK NIFTY": r"bank\s*nifty|nifty bank",
    "NIFTY 50": r"nifty(?:\s*50)?",
    "INFY": "infy|infosys",
    "HDFCBANK": r"hdfc\s*bank",
    "ICICIBANK": r"icici(?:\s*bank)?",
    "RELIANCE": "reliance|ril",
    "TCS": "tcs|tata consultancy services",
    "GOLD": "gold|xau",
    "SILVER": "silver|xag",
}
FACTORS = [
    r"crude|brent|oil",
    r"usd\s*/?\s*inr|rupee",
    r"\bfed\b|federal reserve",
    r"\brbi\b",
    r"recession",
    r"geopolitical escalation|escalating tensions",
    r"fii",
    r"gold demand|demand for gold",
]


def plan(body):
    if body.simulation:
        c = body.simulation
        if not c.factor or len(c.assets) != 1 or c.shock is None:
            return Context()
        return c.model_copy(update={"tool": "scenario"})
    q = body.question.lower().strip()
    prev = body.context

    def has(pattern):
        return re.search(pattern, q) is not None

    rest = q
    assets = []
    for name, pattern in ALIASES.items():
        rest, count = re.subn(r"\b(?:" + pattern + r")\b", " ", rest)
        if count:
            assets.append(name)
    horizon = prev.horizon
    count = re.search(r"\b(\d+)\s*(?:trading )?(?:days?|sessions?|d)\b", q)
    if count:
        horizon = int(count[1])
        if horizon not in HORIZONS:
            return Context()
    elif has("tomorrow|next day|yesterday"):
        horizon = 1
    elif has("week"):
        horizon = 5
    elif has("month"):
        horizon = 21
    factor = next((k for k, pattern in zip(SHOCKS, FACTORS) if has(pattern)), None)
    tool = "help"
    if has("portfolio|my holdings|my positions"):
        tool = "portfolio"
    elif has("backtest|replay|drawdown|sharpe"):
        tool = "backtesting"
    elif has(
        r"prediction history|forecast history|issued|fail|missed|yesterday.*predict"
    ):
        tool = "history"
    elif (
        factor
        and (
            has(
                "scenario|simulate|what if|what-if|lower|higher|increas|decreas|cut|rais|selling|recession|escalation|sector|rises?|falls?|drops?|surge|%"
            )
        )
        or prev.tool == "scenario"
        and (
            has(r"what about|how about|^and |^instead |[0-9]\s*(%|bp|pp|crore)")
            or count
            and not has("predict|forecast|backtest|price")
        )
    ):
        tool = "scenario"
    elif has("geopolit|similar event|war|sanction|election|tariff|conflict|event #"):
        tool = "geopolitics"
    elif has("compare|fundamental|profit|revenue|earnings|ratios|roe"):
        tool = "fundamentals"
    elif has("decision|agents|signal"):
        tool = "decisions"
    elif has("news|headline|sentiment"):
        tool = "news"
    elif has("technical|rsi|macd|moving average"):
        tool = "technical"
    elif has(
        "global|macro|dow jones|nasdaq|s&p|inflation|interest rate|fii|crude|brent|usd/inr"
    ):
        tool = "global"
    elif has("predict|forecast|tomorrow|next week|next month|will |outlook"):
        tool = "forecast"
    elif has("price|histor|close|trend|chart|why|falling|rising"):
        tool = "market"
    elif (
        assets
        or count
        or has("what about|how about|and |risks?|explain|sources|evidence")
    ):
        tool = prev.tool if prev.tool not in ("help", "portfolio") else "market"
    selected = assets or prev.assets
    if tool == "market" and selected and selected[0] in ("GOLD", "SILVER"):
        tool = "metals"
    if (
        tool
        in (
            "forecast",
            "market",
            "technical",
            "metals",
            "backtesting",
            "fundamentals",
            "decisions",
        )
        and not selected
    ):
        return Context()
    event = re.search(r"(?:event\s*#?|#)(\d{1,9})", q)
    kwargs = {}
    if tool == "scenario":
        factor = factor or prev.factor
        if not factor:
            return Context()
        v = re.search(
            r"([+-]?\d+(?:\.\d+)?)\s*(%|bps?|basis points|points|crore|pp)", q
        )
        repeated = (
            prev.tool == "scenario" and factor == prev.factor and prev.shock is not None
        )
        shock = float(v[1]) if v else prev.shock if repeated else SHOCKS[factor][1]
        if v and v[2] == "%" and SHOCKS[factor][2] == "bp":
            shock *= 100
        if has("lower|decreas|cut|selling|drop|fall|decline"):
            shock = -abs(shock)
        elif has("higher|increas|raise|rise|hike"):
            shock = abs(shock)
        if not -1e7 <= shock <= 1e7:
            return Context()
        kwargs = {"factor": factor, "shock": shock, "sectors": has("sector")}
        selected = selected or ["NIFTY 50"]
    return Context(
        tool=tool,
        assets=selected,
        horizon=horizon,
        event_id=int(event[1]) if event and int(event[1]) else prev.event_id,
        **kwargs,
    )


def choose(tool, kinds):
    """Select a lead retrieved statement by index. Never accept generated claims."""
    mode = os.getenv("COPILOT_PROVIDER", "offline")
    if tool == "portfolio" or len(kinds) < 2 or mode not in ("cloud", "ollama"):
        return 0, "offline"
    url = os.getenv("COPILOT_URL", "")
    model = os.getenv("COPILOT_MODEL", "")
    token = os.getenv("COPILOT_API_KEY", "")
    if not model or not url:
        return 0, "offline"
    try:
        parsed = urlsplit(url)
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            return 0, "offline"
        if mode == "cloud" and (not token or parsed.scheme != "https"):
            return 0, "offline"
        if mode == "ollama" and parsed.hostname not in (
            "localhost",
            "127.0.0.1",
            "host.docker.internal",
            "ollama",
            "::1",
        ):
            return 0, "offline"
        messages = [
            {
                "role": "system",
                "content": 'Choose the most pertinent evidence type for this research intent. Return JSON {"lead": 0} with a zero-based integer index only.',
            },
            {
                "role": "user",
                "content": json.dumps({"intent": tool, "evidence_types": kinds}),
            },
        ]
        body = {"model": model, "messages": messages, "stream": False}
        headers = {}
        if mode == "cloud":
            headers["Authorization"] = "Bearer " + token
            body["response_format"] = {"type": "json_object"}
        else:
            body["format"] = "json"
        with httpx.Client(timeout=5, trust_env=False, follow_redirects=False) as client:
            response = client.post(url, json=body, headers=headers)
            response.raise_for_status()
            payload = response.json()
        msg = (
            payload["choices"][0]["message"] if mode == "cloud" else payload["message"]
        )
        lead = json.loads(msg["content"])["lead"]
        if type(lead) is int and 0 <= lead < len(kinds):
            return lead, mode
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        httpx.HTTPError,
        httpx.InvalidURL,
    ):
        pass
    return 0, "offline"
