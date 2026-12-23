import os
from datetime import UTC, datetime, timedelta

import pytest

from backend.simulation import SessionBar, Strategy, fees, simulate
from backend.validation import scores

START = datetime(2020, 1, 1, 9, tzinfo=UTC)


def bar(n, price, **kwargs):
    t = START + timedelta(days=n)
    return SessionBar(
        **(
            {
                "day": t.date(),
                "instrument": "Fixture",
                "open_at": t,
                "close_at": t + timedelta(hours=6),
                "known_at": t,
                "open": price,
                "close": price,
                "lot": 1,
                "prior_volume": 100000,
                "member": True,
                "buy_tax_bps": 0,
                "sell_tax_bps": 0,
                "brokerage_bps": 0,
                "charges_bps": 0,
                "service_tax_pct": 0,
            }
            | kwargs
        )
    )


def trade(bars):
    return simulate(
        [],
        bars,
        1,
        Strategy(model="Buy and hold", capital=1000, allocation=1, slippage_bps=0),
    )


def test_split_dividend_roll_and_liquidity():
    assert (
        trade([bar(0, 100), bar(1, 50, split=2, dividend=2), bar(2, 51)])["curve"][-1][
            "equity"
        ]
        == 1040
    )
    assert (
        trade([bar(0, 100, prior_volume=100), bar(1, 105)])["curve"][-1]["equity"]
        == 1005
    )
    assert trade([bar(0, 100, member=False), bar(1, 110)])["stats"]["trades"] == 0
    bars = [
        bar(0, 100, contract="A"),
        bar(1, 80, contract="B", old_open=102, old_volume=10000),
        bar(2, 83, contract="B"),
    ]
    out = trade(bars)
    assert out["rolls"] == 1 and out["curve"][-1]["equity"] == 1050
    with pytest.raises(ValueError, match="exit liquidity"):
        trade([bar(0, 100), bar(1, 98, prior_volume=0)])


def test_costs_and_drawdown():
    b = bar(
        0,
        100,
        brokerage_bps=30,
        brokerage_cap=1,
        charges_bps=20,
        service_tax_pct=10,
        buy_tax_bps=5,
    )
    assert fees(b, 10, 100, True, 4) == pytest.approx(
        {"slippage": 0.4, "brokerage": 1, "tax": 0.8, "charges": 2}
    )
    result = trade([bar(0, 100), bar(1, 80)])
    assert result["stats"]["max_drawdown_pct"] == pytest.approx(-20)
    assert result["stats"]["avg_loss"] == -200
    with pytest.raises(ValueError):
        bar(0, 100, known_at=START + timedelta(days=1))


def test_strict_next_open():
    row = {"at": START.isoformat(), "probabilities": {}, "returns": {"Linear": 2}}
    out = simulate(
        [row],
        [bar(0, 10), bar(1, 20), bar(2, 21)],
        1,
        Strategy(model="Linear", capital=100, allocation=1, slippage_bps=0),
    )
    assert out["curve"][-1]["equity"] == 105


def test_confidence():
    row = {
        "actual": 1,
        "band": 0.5,
        "returns": {"Ensemble": 2},
        "probabilities": {"Ensemble": [0.1, 0.1, 0.8]},
    }
    out = scores([row], "Ensemble")
    assert out["brier"] == pytest.approx(0.06) and out["ece"] == pytest.approx(0.2)
    assert out["mae"] == out["rmse"] == out["accuracy"] == 1


def seed(conn, path):
    import numpy as np
    import pandas as pd

    from backend import models as m

    times = pd.bdate_range("2016-01-01", periods=1250, tz="UTC")
    rng = np.random.default_rng(37)
    series = 100 * np.exp(rng.normal(0, 0.012, len(times)).cumsum())
    entries = []
    for i, (t, p) in enumerate(zip(times, series)):
        b = bar((t.date() - START.date()).days, float(p))
        entries.append(b.model_dump_json())
        stamp = b.close_at
        conn.add(
            m.MetalObservation(
                source="Unit fixture",
                series="SILVER_SPOT",
                instrument="Spot",
                timing="exact",
                value=float(p),
                unit="USD/troy oz",
                observed_at=stamp,
                available_at=stamp,
                published_at=stamp,
            )
        )
    path.write_text("\n".join(entries))
    conn.flush()


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="Disposable DB only")
def test_archive(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    from sqlalchemy.orm import Session

    from backend.main import app
    from backend.storage import db, session
    from machine_learning.backtest import build

    monkeypatch.setenv("MARKET_HOLIDAYS", "{}")
    with Session(db) as conn:
        path = tmp_path / "input.jsonl"
        seed(conn, path)
        for window in (0, 600):
            _, summary = build(conn, "SILVER", 3, window, "Unit fixture · Spot", path)
            assert summary["status"] == "Experimental"
        app.dependency_overrides[session] = lambda: conn
        try:
            with TestClient(app) as client:
                versions = client.get("/api/v1/replays").json()
                assert len(versions) >= 2
                assert client.get("/api/v1/issued-forecasts").status_code == 200
                for entry in versions[:2]:
                    url = "/api/v1/replays/" + str(entry["id"])
                    result = client.post(url, json={"period": "holdout"}).json()
                    assert result["execution_error"] is None
                    assert len(result["comparison"]) == 12
                    assert result["points"][0]["day"] == summary["holdout"]
                    assert client.post(url, json={"allocation": 2}).status_code == 422
                for table in ("predictions", "model_versions"):
                    for action in (
                        "DELETE FROM " + table,
                        "UPDATE " + table + " SET source='changed'",
                    ):
                        with (
                            pytest.raises(DBAPIError, match="append-only"),
                            conn.begin_nested(),
                        ):
                            conn.execute(text(action))
        finally:
            app.dependency_overrides.pop(session)


def test_entry_costs_and_lots():
    bars = [bar(0, 100, lot=2, charges_bps=10), bar(1, 90, lot=2, charges_bps=10)]
    result = trade(bars)
    assert result["curve"][0]["units"] == 8
    assert result["curve"][-1]["equity"] == pytest.approx(918.48)


def test_regimes():
    pd = pytest.importorskip("pandas")
    pytest.importorskip("catboost")
    from machine_learning.backtest import regimes

    row = pd.Series(
        {
            "return_20": -17,
            "sigma": 3,
            "daily": -6,
            "change_REPO": 25,
            "geo_risk": 75,
            "elections": 1,
            "level_ININF": 7,
        }
    )
    assert set(regimes(row)) == {
        "Bear",
        "Crash",
        "High volatility",
        "Rate change",
        "Election",
        "Geopolitical crisis",
        "Inflation",
    }
    row["return_20"] = 7
    assert "Bull" in regimes(row)
    row["return_20"] = 0
    assert "Sideways" in regimes(row)
