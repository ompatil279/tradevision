import os
from datetime import UTC, date, datetime, timedelta
from math import log, sqrt
from random import Random
from statistics import correlation, stdev
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.global_data import Observation, store_rows
from backend.global_engine import (
    WINDOWS,
    Point,
    analyse,
    coefficient,
    move,
    premarket,
    regime,
    replay,
)
from backend.main import app
from backend.storage import db


@pytest.mark.parametrize("window", WINDOWS)
def test_rolling_formula(window):
    rng = Random(9)
    x = [rng.uniform(-1, 1) for _ in range(800)]
    y = [2 * rng.random() + 0.4 * v for v in x]
    for lag in range(-3, 4):
        a, b = x[-window:], y[-window:]
        pairs = [
            (value, b[i + lag]) for i, value in enumerate(a) if 0 <= i + lag < len(b)
        ]
        actual = coefficient(x, y, window, lag)
        assert actual["n"] == len(pairs)
        if len(pairs) < 5:
            assert actual["r"] is None
        else:
            assert actual["r"] == pytest.approx(
                correlation(*zip(*pairs)), abs=0.00000051
            )
    assert coefficient([1] * window, [2] * window, window)["r"] is None
    assert coefficient(x[: window - 1], y[: window - 1], window)["r"] is None


def test_missing_leading_and_transform():
    x = [0.1, 0.4, None, -0.1, 0.3, 0.5, 0.8, -0.2, 0, 0.4]
    y = [0.7] + x[:-1]
    assert coefficient(x, y, 10, 1) == {"n": 8, "r": 1}
    assert coefficient(x, y, 10, -1)["r"] != 1
    for k, v, p, answer in [
        ("SPX", 110, 100, 10),
        ("US10Y", 4.1, 4, 10),
        ("FEDHIGH", 5, 5.25, -25),
        ("INPMI", 52, 50, 2),
        ("VIX", 12, 15, -3),
        ("FII", -10, 20, -10),
        ("UNRATE", 4.2, 4, 0.2),
    ]:
        assert move(k, v, p) == pytest.approx(answer)
    assert move("RRP", 1, 0) is None


def test_release_replay_and_dst():
    cutoff = premarket(date(2025, 3, 10))
    ny = ZoneInfo("America/New_York")
    fri = datetime(2025, 3, 7, 16, tzinfo=ny)
    mon = datetime(2025, 3, 10, 16, tzinfo=ny)
    assert (mon.astimezone(UTC) - fri.astimezone(UTC)).total_seconds() == 71 * 3600
    initial = Point(fri, fri, fri, 100, "a")
    late = Point(mon, mon, cutoff + timedelta(days=1, minutes=1), 110, "a")
    correction = Point(
        mon, cutoff + timedelta(days=3), cutoff + timedelta(days=3), 107, "a"
    )
    times = [cutoff + timedelta(days=i) for i in range(5)]
    events = replay("SPX", [correction, late, initial], times)
    assert events[1][0].value == 100
    assert events[2][2] == pytest.approx(10)
    assert events[3][2] == pytest.approx(100 * (107 / 110 - 1))
    assert events[4][2] is None


def test_regimes_and_independent_volatility():
    prices = [100 + i for i in range(20)] + [80]
    result = regime(prices, 20, 43)
    assert result["crisis"] is True
    assert result["risk"] == "Risk-off" and result["trend"] == "Bearish"
    assert result["volatility"] == "High volatility"
    assert result["annualized"] == pytest.approx(
        stdev([log(prices[i] / prices[i - 1]) for i in range(1, 21)]) * sqrt(252) * 100
    )
    assert result["drawdown"] == pytest.approx((80 / 119 - 1) * 100)
    stable = regime([100] * 21, 72, 12)
    assert (stable["risk"], stable["trend"], stable["volatility"]) == (
        "Risk-on",
        "Sideways",
        "Low volatility",
    )
    assert regime(list(range(100, 125)), 50, None)["trend"] == "Bullish"
    assert regime([], None, None)["crisis"] is None


def test_sessions_and_rolling_endpoints():
    cutoff = premarket(date(2025, 6, 30))
    days = sorted(
        [
            cutoff - timedelta(days=i)
            for i in range(1, 150)
            if (cutoff - timedelta(days=i)).weekday() < 5
        ]
    )
    data = {"NIFTY": [], "SPX": []}
    a = b = 100
    rng = Random(7)
    for day in days:
        later = day + timedelta(hours=7)
        a *= 1 + rng.random() / 100
        b *= 1 + rng.random() / 100
        data["NIFTY"].append(Point(later, later, later, a, "india"))
        earlier = day - timedelta(hours=6)
        data["SPX"].append(Point(earlier, earlier, earlier, b, "US"))
    result = analyse(data, cutoff, "SPX", 30)
    assert result["sessions"] == len(days) - 1
    assert result["rolling"][-1]["r"] == result["matrix"]["SPX"][30]["r"]

    def returns(key):
        v = [p.value for p in data[key]]
        return [v[i] / v[i - 1] - 1 for i in range(1, len(v))]

    assert result["rolling"][-2]["r"] == pytest.approx(
        correlation(returns("NIFTY")[-31:-1], returns("SPX")[-31:-1]), abs=1e-6
    )
    data["SPX"].append(Point(cutoff, cutoff, cutoff + timedelta(days=1), 2, "future"))
    assert analyse(data, cutoff, "SPX", 30) == result


def test_demo_endpoint():
    with TestClient(app) as client:
        result = client.get("/api/v1/global/report?mode=demo&day=2025-01-03").json()
        assert result["demo"] and len(result["rolling"]) == 60
        assert result["matrix"]["SPX"]["756"]["n"] == 756
        assert client.get("/api/v1/global/report?window=21").status_code == 422


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="Disposable DB required")
def test_revisions_and_schedule():
    def obs(value, published, scheduled=None):
        return Observation(
            series="INPMI",
            unit="points",
            value=value,
            source="integration",
            observed_at="2025-01-01T00:00Z",
            published_at=published,
            available_at=published,
            scheduled_for=scheduled,
        )

    points = [
        (obs(50, "2025-02-03T02:00Z"), "exact"),
        (obs(51, "2025-02-04T03:16Z"), "exact"),
        (obs(None, "2025-02-02T02:00Z", "2025-02-03T02:00Z"), "exact"),
    ]
    with pytest.raises(ValidationError):
        obs(1, "2024-12-12T12:00Z")
    with Session(db) as s:
        assert store_rows(s, points)["new"] == 3
        assert store_rows(s, points)["new"] == 0
    with TestClient(app) as client:

        def view(day):
            return client.get("/api/v1/global/report?day=2025-02-" + day).json()

        assert view("02")["calendar"][0]["scheduled"]
        assert view("04")["calendar"][0]["value"] == 50
        latest = view("05")
        assert (
            latest["calendar"][0]["value"] == 51 and latest["calendar"][0]["revision"]
        )
        assert latest["matrix"]["SPX"]["7"]["r"] is None


def test_delayed_target_and_threshold_boundaries():
    from backend.global_engine import target_data

    cutoff = premarket(date(2025, 1, 10))
    first = cutoff - timedelta(days=4, hours=17)
    second = first + timedelta(days=1)
    late = second + timedelta(days=2)
    rows = [Point(first, first, first, 100, "a"), Point(second, late, late, 102, "a")]
    assert target_data(rows, cutoff)[1] == [None]
    for last in (98, 102):
        assert regime([100] * 20 + [last], 50, None)["trend"] == "Sideways"
    assert regime([100] * 20 + [90], 50, 40)["crisis"] is True


def test_vintage_pagination_and_dst(monkeypatch):
    import httpx

    from backend import global_data as feeds

    def page(url, params):
        vintage = ["2025-03-08", "2025-03-09"][params["offset"]]
        row = {
            "date": "2025-01-01",
            "realtime_start": vintage,
            "value": str(10 + params["offset"]),
        }
        return httpx.Response(200, json={"observations": [row], "count": 2})

    monkeypatch.setattr(feeds, "request", page)
    monkeypatch.setenv("FRED_API_KEY", "fixture")
    rows = list(feeds.vintage("USGDP", date(2025, 1, 1), date(2025, 3, 10)))
    assert [row.value for row, _ in rows] == [10, 11]
    assert [row.available_at.astimezone(UTC).hour for row, _ in rows] == [6, 5]
    assert all(timing == "vintage-day" for _, timing in rows)


def test_inflation_uses_same_month_prior_year(monkeypatch):
    import httpx

    from backend import global_data as feeds

    def response(url, params):
        data = [
            {"year": str(year), "period": period, "value": str(value)}
            for year, period, value in [
                (2024, "M01", 200),
                (2024, "M12", 202),
                (2025, "M01", 210),
            ]
        ]
        return httpx.Response(
            200,
            json={
                "status": "REQUEST_SUCCEEDED",
                "Results": {"series": [{"data": data}]},
            },
        )

    monkeypatch.setattr(feeds, "request", response)
    values = {
        r.series: r.value
        for r, _ in feeds.public("bls", date(2025, 1, 1), date(2025, 1, 31))
    }
    assert values["USINF"] == 5


def test_incomplete_nifty_session_grid(monkeypatch):
    from backend.global_engine import target_data

    cutoff = premarket(date(2025, 2, 5))
    dates = [date(2025, 1, 1) + timedelta(days=i) for i in range(35)]
    points = []
    for d in dates:
        if d.weekday() < 5 and d != date(2025, 2, 3):
            close = premarket(d) + timedelta(hours=7)
            points.append(Point(close, close, close, 100 + len(points), "test"))
    monkeypatch.setenv("MARKET_HOLIDAYS", "{}")
    days, returns = target_data(points, cutoff)
    assert days[-2:] == [date(2025, 2, 3), date(2025, 2, 4)]
    assert returns[-2:] == [None, None]
    assert analyse({"NIFTY": points}, cutoff, "SPX", 7)["regime"]["return20"] is None
    monkeypatch.setenv("MARKET_HOLIDAYS", '{"NSE":["2025-02-03"]}')
    assert target_data(points, cutoff)[1][-1] == pytest.approx(100 / points[-2].value)
    assert (
        analyse({"NIFTY": points}, cutoff, "SPX", 7)["regime"]["return20"] is not None
    )
