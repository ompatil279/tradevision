from datetime import UTC, datetime, timedelta
from math import log, sin
from statistics import mean, pstdev

import pytest

from backend.technical import describe


def fixture(n):
    bars = []
    for i in range(n):
        c = 120 + sin(i / 4) * 5 + i * 0.22
        bars.append(
            {
                "open": c - 0.5,
                "high": c + 2,
                "low": c - 2,
                "close": c,
                "volume": 100 + i,
                "observed_at": datetime(2024, 1, 1, tzinfo=UTC) + timedelta(days=i),
            }
        )
    return bars


def test_reference():
    bars = fixture(250)
    closes = [r["close"] for r in bars]
    v = describe(bars, "1d", "UTC")["values"]
    assert v["SMA 20"] == pytest.approx(mean(closes[-20:]))
    ema = mean(closes[:20])
    for price in closes[20:]:
        ema += (price - ema) * 2 / 21
    assert v["EMA 20"] == pytest.approx(ema)
    assert v["Bollinger upper"] == pytest.approx(
        mean(closes[-20:]) + 2 * pstdev(closes[-20:])
    )
    assert v["ATR 14"] == pytest.approx(4)
    assert v["ROC 10"] == pytest.approx(100 * (closes[-1] / closes[-11] - 1))
    assert v["VWAP"] == pytest.approx(
        sum(r["close"] * r["volume"] for r in bars[-20:])
        / sum(r["volume"] for r in bars[-20:])
    )
    assert v["Volatility 20"] == pytest.approx(
        100 * pstdev(log(closes[i] / closes[i - 1]) for i in range(-20, 0))
    )
    diffs = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gain = mean(max(x, 0) for x in diffs[:14])
    loss = mean(max(-x, 0) for x in diffs[:14])
    for d in diffs[14:]:
        gain = (gain * 13 + max(d, 0)) / 14
        loss = (loss * 13 + max(-d, 0)) / 14
    assert v["RSI 14"] == pytest.approx(100 * gain / (gain + loss))


def test_prefix_and_warmup():
    bars = fixture(200)
    early = describe(bars[:100], "1d", "UTC")
    later = describe(bars, "1d", "UTC")
    for key, row in early["lines"].items():
        assert row == later["lines"][key][:100], key
    assert early["values"]["SMA 200"] is None
    assert len(early["votes"]) == 3 and abs(early["score"]) <= 3
    assert describe([], "1d", "UTC") is None
    assert describe(bars[:1], "1d", "UTC")["score"] is None
    bars[-1]["volume"] = None
    stale = describe(bars, "1d", "UTC")
    assert stale["votes"]["volume"] is None
    assert stale["lines"]["OBV"][:100] == early["lines"]["OBV"]


def test_intraday_reset_and_breakout():
    bars = fixture(55)
    bars[-1].update(open=299, high=301, low=299, close=300, volume=8000)
    output = describe(bars, "5m", "Asia/Kolkata")
    assert output["values"]["VWAP"] == 300
    assert {"Gap up", "Volume spike", "20-bar breakout"} <= set(output["patterns"])


def test_rolling_volume_recovery():
    bars = fixture(55)
    bars[-21]["volume"] = None
    result = describe(bars, "1d", "UTC")
    assert result["lines"]["VWAP"][-2] is None
    total = sum(b["volume"] for b in bars[-20:])
    weighted = sum(
        b["volume"] * (b["high"] + b["low"] + b["close"]) / 3 for b in bars[-20:]
    )
    assert result["values"]["VWAP"] == pytest.approx(weighted / total)
    assert result["values"]["Volume SMA 20"] == pytest.approx(total / 20)
    assert result["values"]["OBV"] is None
