"""All values are synthetic and transaction-local."""

import os
from datetime import UTC, datetime, timedelta

import pytest

from backend.decisions import decide


def fixture(now, sign=1, second=True):
    t = now.isoformat()
    p = (
        [0.1, 0.15, 0.75]
        if sign > 0
        else [0.75, 0.15, 0.1]
        if sign < 0
        else [0.2, 0.6, 0.2]
    )
    state = {
        "at": t,
        "days": 4,
        "field": "daily",
        "value": sign,
        "deviation": sign,
        "skill": 0.2,
        "correlations": [0.2, 0.3, 0.2],
        "samples": [25] * 3,
        "sources": ["test"],
        "overlap": {},
    }
    agents = {"Market Data": state}
    if second:
        agents["News Sentiment"] = {**state, "field": "market_sentiment"}
    rows = []
    for n in range(15, 0, -1):
        end = now - timedelta(days=2 * n)
        rows.append(
            {
                "at": (end - timedelta(days=1)).isoformat(),
                "end": end.isoformat(),
                "period": "holdout",
                "probabilities": {"Ensemble": p},
                "actual": sign,
                "regimes": ["Bull"],
            }
        )
    return {
        "version": "test",
        "summary": {
            "asset": "NIFTY 50",
            "source": "test",
            "horizon": 1,
            "status": "Validated",
            "checks": {str(i): True for i in range(10)},
        },
        "rows": rows,
        "evidence": {
            "price": 100,
            "observed": t,
            "regimes": ["Bull"],
            "agents": agents,
            "forecast": {
                "price": 100,
                "at": t,
                "probabilities": p,
                "expected": 2 * sign,
                "interval": [-3, 3],
                "band": 0.5,
                "volatility": 1,
            },
        },
    }


@pytest.mark.parametrize(
    ("sign", "second", "label"),
    [
        (1, True, "Strong bullish"),
        (1, False, "Bullish"),
        (-1, True, "Strong bearish"),
        (-1, False, "Bearish"),
        (0, True, "Neutral"),
    ],
)
def test_classifications(sign, second, label):
    now = datetime.now(UTC)
    result = decide(fixture(now, sign, second), now, [])
    assert len(result["agents"]) == 12
    assert result["classification"] == label
    if sign:
        setup = result["setup"]
        assert setup["stop"] == 100 - sign and setup["reward_per_risk"] == 2
        assert setup["comparable"]["count"] == 15
    else:
        assert result["setup"] is None


def test_gates_and_conflicts():
    now = datetime.now(UTC)
    data = fixture(now)
    assert decide(None, now, [])["classification"] == "Insufficient data"
    assert not decide(data, now, [], True)["setup"]
    assert not decide(data, now + timedelta(days=5), [])["setup"]
    event = {"time": now + timedelta(hours=1), "source": "test"}
    assert decide(data, now, [event])["classification"] == "No trade"
    news = data["evidence"]["agents"]["News Sentiment"]
    news["deviation"] = -1
    result = decide(data, now, [])
    assert result["classification"] == "No trade" and result["conflicts"] == [
        "News Sentiment"
    ]
    news["overlap"] = {"Market Data": -0.92}
    assert decide(data, now, [])["classification"] == "Bullish"
    data["summary"]["checks"]["0"] = False
    assert decide(data, now, [])["classification"] == "Insufficient data"
    assert not decide(data, now, [])["setup"]


def test_no_overlap_or_invalid_probability():
    now = datetime.now(UTC)
    data = fixture(now)
    data["rows"] *= 2
    assert decide(data, now, [])["setup"]["comparable"]["count"] == 15
    data["rows"] = data["rows"][:5]
    assert not decide(data, now, [])["setup"]
    data["evidence"]["forecast"]["probabilities"] = [1, 1, 1]
    assert decide(data, now, [])["classification"] == "Insufficient data"


def test_profile_ignores_holdout():
    pd = pytest.importorskip("pandas")
    import numpy as np

    from machine_learning.evidence import profile

    index = pd.date_range("2020-01-01", periods=201, tz="UTC")
    x = np.random.default_rng(72).normal(size=len(index))
    frame = pd.DataFrame({"daily": x, "trend": x}, index=index)
    rows = [
        {
            "at": t.isoformat(),
            "end": index[i + 1].isoformat(),
            "actual": x[i],
            "fold": (i - 40) // 40,
            "period": "development" if i < 160 else "holdout",
        }
        for i, t in enumerate(index[:-1])
        if i >= 40
    ]
    a = profile(frame, rows, {}, "test", index[-1])
    assert a["Technical Analysis"]["skill"] > 0.8
    assert "Market Data" in a["Technical Analysis"]["overlap"]
    for r in rows:
        if r["period"] == "holdout":
            r["actual"] *= -10
    assert profile(frame, rows, {}, "test", index[-1]) == a


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="Disposable database only")
def test_api():
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from backend import models as m
    from backend.main import app
    from backend.storage import db, session

    now = datetime.now(UTC) - timedelta(minutes=1)
    data = fixture(now)
    data["summary"].update(asset="GOLD", source="test · fixture")

    def close(at):
        return m.MetalObservation(
            source="test",
            series="GOLD_SPOT",
            unit="USD/troy oz",
            instrument="fixture",
            value=100,
            timing="exact",
            observed_at=at,
            published_at=at,
            available_at=at,
        )

    with Session(db) as conn:
        conn.add(close(now))
        conn.add(
            m.ModelVersion(
                source="tv12",
                name="replay/GOLD/1",
                version="test",
                metrics=data,
                observed_at=now,
                published_at=now,
                available_at=now,
                trained_until=now,
            )
        )
        conn.flush()
        app.dependency_overrides[session] = lambda: conn
        try:
            with TestClient(app) as client:
                path = "/api/v1/decisions?asset=GOLD"
                assert client.get(path + "&horizon=2").status_code == 422
                assert client.get(path).json()["setup"]
                conn.add(close(now + timedelta(seconds=20)))
                conn.flush()
                assert client.get(path).json()["classification"] == "Insufficient data"
                for asset in ("GOLD", "NIFTY 50", "TCS", "SILVER"):
                    x = client.get(
                        "/api/v1/decisions", params={"asset": asset, "horizon": 21}
                    ).json()
                    assert len(x["agents"]) == 12 and x["setup"] is None
        finally:
            app.dependency_overrides.pop(session)


def test_event_and_weak_evidence_filters():
    now = datetime.now(UTC)
    data = fixture(now)
    data["evidence"]["agents"]["News Sentiment"]["skill"] = 0.01
    assert decide(data, now, [])["classification"] == "Bullish"
    data["evidence"]["agents"]["Market Data"]["sources"] = []
    assert decide(data, now, [])["classification"] == "Insufficient data"
    for regime in ("Crash", "Geopolitical crisis"):
        case = fixture(now)
        case["evidence"]["regimes"].append(regime)
        assert decide(case, now, [])["classification"] == "No trade"
