"""Test fixtures only. No generated series in the application."""

import os
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.main import app
from backend.metal_api import ratio
from backend.metal_data import Input, store
from backend.metal_engine import (
    DAY,
    Reading,
    Tape,
    compare,
    convert,
    labels,
    seasonality,
    silver_features,
    volatility,
)
from backend.storage import db

T = datetime(2023, 1, 2, 12, tzinfo=UTC)


def point(i, v):
    return Reading(T + i * DAY, T + i * DAY, v, "test")


def test_currency():
    assert convert("GOLD", 31.1034768, 80) == pytest.approx(800)
    assert convert("SILVER", 31.1034768, 80) == pytest.approx(80000)
    result = compare(
        "GOLD",
        [point(0, 100), point(1, 105)],
        [point(0, 80), point(1, 81), point(2, 90)],
        {"Delhi": [point(1, 3000)]},
    )
    f = result["impact"]
    assert f["fx"] == pytest.approx(convert("GOLD", 105, 1))
    assert f["metal"] + f["fx"] == pytest.approx(f["net"])
    assert result["local"][0]["reference"] == convert("GOLD", 105, 81)
    assert not compare("GOLD", [point(0, 100)], [point(1, 80)], {})["converted"]


def test_alignment():
    data = {
        "GOLD_SPOT": [point(0, 100)],
        "SILVER_SPOT": [point(0, 2)],
        "SUPPLY": [point(0, 98)],
        "DEMAND": [point(0, 100), point(1, 99)],
    }
    tape = Tape(data, [], [])
    tape.advance(T)
    assert silver_features(tape)["balance_moz"] == -2
    assert silver_features(tape)["gold_silver_ratio"] == 50
    tape.advance(T + DAY)
    assert silver_features(tape)["balance_moz"] is None
    tape.advance(T + 6 * DAY)
    assert silver_features(tape)["gold_silver_ratio"] is None
    assert not ratio(point(0, 100), point(1, 2), "SPOT")


@pytest.mark.parametrize("metal", ["GOLD", "SILVER"])
def test_dataset(metal, monkeypatch):
    monkeypatch.setenv("MARKET_HOLIDAYS", "{}")
    prices = [point(i, 100 + i) for i in range(140) if i % 7 < 5]
    data = {
        metal + "_SPOT": prices,
        "DXY": [point(0, 90), Reading(T, T + DAY, 94, "revision")],
    }
    samples = labels(metal, Tape(data, [], []), T + 140 * DAY)
    for h in [1, 3, 5, 21, 63]:
        rows = [r for r in samples if r["horizon"] == h]
        assert len(rows) == 100 - h
        assert rows[0]["realised_return_pct"] == pytest.approx(prices[h].value - 100)
        assert rows[0]["DXY"] == 90 and rows[1]["DXY"] == 94
        assert all(
            r["feature_cutoff"] < r["target_at"] <= r["label_available_at"]
            for r in rows
        )
    assert volatility(prices) == pytest.approx(
        np.std(np.diff(np.log([p.value for p in prices[-21:]])), ddof=1)
        * np.sqrt(252)
        * 100
    )
    prices.pop(1)
    assert not labels(metal, Tape(data, [], []), T + 2 * DAY)
    monkeypatch.setenv("MARKET_HOLIDAYS", '{"METALS":["2023-01-03"]}')
    assert len(labels(metal, Tape(data, [], []), T + 2 * DAY)) == 1


def test_seasons_and_quotes():
    rows = [point(0, 100), point(31, 110), point(95, 120)]
    assert len(seasonality(rows)) == 1
    assert seasonality(rows)[0]["return_pct"] == pytest.approx(10)
    assert not labels(
        "GOLD", Tape({"GOLD_MONTHLY": rows, "GOLD_QUOTE": rows}, [], []), T + 100 * DAY
    )


def entry(i=0, **kw):
    at = T + i * DAY
    return Input.model_validate(
        {
            "series": "GOLD_SPOT",
            "source": "Test bullion",
            "value": 100 + i,
            "unit": "USD/troy oz",
            "observed_at": at,
            "published_at": at,
            "available_at": at,
        }
        | kw
    )


def test_contract_validation():
    for change in [
        {"value": 0},
        {"unit": "USD/kg"},
        {"series": "GOLD_MCX", "unit": "INR/10g"},
        {"published_at": T - timedelta(seconds=1)},
    ]:
        with pytest.raises(ValueError):
            entry(**change)


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="disposable database only")
def test_import_and_api():
    contracts = [
        entry(series="GOLD_MCX", instrument="A", unit="INR/10g", expiry=d, value=v)
        for d, v in [("2023-02-01", 150), ("2023-03-01", 155)]
    ]
    records = [
        entry(),
        entry(1),
        *contracts,
        entry(value=102, available_at=T + 3 * DAY),
    ]
    with Session(db) as c:
        store(c, records)
        assert not store(c, records)["inserted"]
    with TestClient(app) as client:
        base = "/api/v1/metals/"
        params = {"as_of": (T + DAY).isoformat()}
        report = client.get(base + "dashboard", params=params).json()["metals"]["GOLD"]
        assert len(report["comparison"]["local"]) == 2
        assert report["features"]["mcx_price_inr"] == 150
        assert report["series"][0]["points"][0][1] == 100
        r = client.get(base + "dataset", params={"horizon": 1, **params})
        assert r.json()["rows"][0]["realised_return_pct"] == pytest.approx(1)
        assert client.get(base + "dataset?horizon=2").status_code == 422


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="disposable database only")
def test_spot_and_fx_interoperability():
    from backend import models as m
    from backend.geo_study import prices
    from backend.global_api import read_inputs
    from backend.metal_api import inputs

    at = T - 400 * DAY

    def sample(series, value):
        return entry(
            series=series, value=value, observed_at=at, published_at=at, available_at=at
        )

    with Session(db) as c:
        store(
            c,
            [
                sample("SILVER_SPOT", 23),
                sample("SILVER_QUOTE", 99),
                sample("SILVER_MONTHLY", 97),
            ],
        )
        c.add(
            m.EconomicIndicator(
                series="USD/INR",
                country="IN",
                source="frankfurter",
                observed_at=at,
                available_at=at,
                published_at=at,
                unit="INR per USD",
                value=75,
            )
        )
        c.flush()
        assert "SILVER" not in read_inputs(c, at - DAY)[0]
        assert [p.value for p in read_inputs(c, at)[0]["SILVER"]] == [23]
        assert "SILVER" not in prices(c, at, {"SILVER"})
        assert [p.value for p in prices(c, at + DAY, {"SILVER"})["SILVER"].rows] == [23]
        assert inputs(c, at)[0]["USD/INR", "frankfurter"][0].value == 75
