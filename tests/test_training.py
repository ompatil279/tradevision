import numpy as np
import pytest

pd = pytest.importorskip("pandas")
pytest.importorskip("catboost")
from machine_learning.engine import Insufficient, percentages, run, split
from machine_learning.features import dataset


def sample():
    times = pd.bdate_range("2020-01-01", periods=850, tz="UTC")
    r = np.random.default_rng(52).normal(size=len(times))
    for i in range(1, len(r)):
        r[i] += 0.68 * r[i - 1]
    return pd.DataFrame(
        {
            "known": times,
            "observed": times,
            "price": 100 * np.exp(np.cumsum(r) / 100),
            "session": np.arange(len(r)),
        },
        index=times,
    )


@pytest.mark.parametrize("h", [1, 3, 5, 21])
def test_purge(h):
    raw = sample()
    data, fields = dataset(raw, h)
    d = data.dropna(subset=["end"])
    folds, tr, cal, test = split(d)
    for a, b in [*folds, (tr, cal), (cal, test)]:
        assert d.end.iloc[a].max() < d.index[b].min()
    assert d.target.iloc[0] == pytest.approx(
        100 * (d.price.iloc[h] / d.price.iloc[0] - 1)
    )
    raw.iloc[-50:, 2] *= 2
    changed, _ = dataset(raw, h)
    pd.testing.assert_frame_equal(data[fields].iloc[:-50], changed[fields].iloc[:-50])
    assert sum(percentages(np.array([1 / 3] * 3)).values()) == pytest.approx(100)


def test_engine():
    d, f = dataset(sample(), 1)
    result = run(d, f, 1)
    assert len(result["rmse"]) == 9
    assert 0 <= result["brier"] <= 2
    assert sum(result["weights"].values()) == pytest.approx(1)
    if "prediction" in result:
        p = result["prediction"]
        assert sum(p["probabilities"].values()) == pytest.approx(100)
        assert p["interval"][0] <= p["interval"][1]
    else:
        assert "baseline" in result["validation"]
    with pytest.raises(Insufficient):
        run(d.tail(50), f, 1)


def test_missing_session():
    raw = sample()
    raw.iloc[400, 2] = np.nan
    d, _ = dataset(raw, 5)
    assert pd.isna(d.loc[raw.index[396], "end"])
    assert raw.index[416] not in d.index


def test_database_pipeline(monkeypatch):
    import os

    if os.getenv("TV_TEST_DB") != "1":
        pytest.skip("Disposable database required")
    from datetime import UTC, datetime

    from fastapi.testclient import TestClient
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from backend import models as m
    from backend.auth import session
    from backend.main import app
    from backend.storage import db
    from machine_learning.train import experiment

    monkeypatch.setenv("MARKET_HOLIDAYS", "{}")
    with Session(db) as conn:
        now = datetime.now(UTC)
        stamps = {
            "source": "test-fixture",
            "published_at": now,
            "observed_at": now,
            "available_at": now,
        }
        ex = conn.scalar(select(m.Exchange).where(m.Exchange.code == "NSE"))
        if ex is None:
            ex = m.Exchange(**stamps, code="NSE", name="NSE", timezone="Asia/Kolkata")
            conn.add(ex)
            conn.flush()
        a = conn.scalar(
            select(m.Asset).filter_by(symbol="ICICIBANK", exchange_id=ex.id)
        )
        if a is None:
            a = m.Asset(
                **stamps,
                exchange_id=ex.id,
                symbol="ICICIBANK",
                name="Fixture",
                currency="INR",
                kind="equity",
            )
            conn.add(a)
        conn.add(
            m.Provider(**stamps, name="test-fixture", requires_key=False, mode="eod")
        )
        conn.flush()
        for t, p in zip(pd.bdate_range(end=now, periods=850), sample().price):
            conn.add(
                m.HistoricalPrice(
                    asset_id=a.id,
                    source="test-fixture",
                    published_at=t,
                    observed_at=t,
                    available_at=t,
                    timeframe="1d",
                    open=p,
                    high=p,
                    low=p,
                    close=p,
                )
            )
        conn.flush()
        result = experiment(conn, a.symbol, 1, "test-fixture")
        assert "rmse" in result
        assert experiment(conn, a.symbol, 1, "test-fixture")["rmse"] == result["rmse"]
        app.dependency_overrides[session] = lambda: conn
        try:
            with TestClient(app) as client:
                url = "/api/v1/forecasts?asset=ICICIBANK"
                assert client.get(url + "&horizon=2").status_code == 422
                runs = client.get(url).json()["runs"]
                assert len(runs) == 1 and runs[0]["experimental"]
                assert runs[0]["validation"] == result["validation"]
        finally:
            app.dependency_overrides.pop(session)


@pytest.mark.parametrize("h", [1, 3, 5, 21])
def test_nonlinear_fixture(h):
    # Known synthetic signal exercises both passing and abstaining paths.
    s = sample()
    rng = np.random.default_rng(7)
    z = rng.uniform(-2, 2, len(s))
    daily = np.roll(np.sign(z) * (abs(z) > 1) * 1.5, 1) + rng.normal(size=len(s)) * 0.16
    s["price"] = 100 * np.exp(np.cumsum(daily) / 100)
    d, f = dataset(s, h)
    d["driver"] = z[-len(d) :]
    result = run(d, f + ["driver"], h)
    assert len(result["walk_forward"][2]) == 3
    if h == 1:
        p = result["prediction"]
        assert sum(p["probabilities"].values()) == pytest.approx(100)
        assert p["expected_price"] == pytest.approx(
            p["current_price"] * (1 + p["expected_return"] / 100)
        )
        assert p["expected_volatility"] > 0
        assert "driver" in p["shap"]
    if h == 21:
        assert "prediction" not in result
        assert "baseline" in result["validation"]


def test_final_outcomes_do_not_affect_fit():
    d, f = dataset(sample(), 3)
    first = run(d, f, 3)
    test = split(d[d.end.notna()])[-1]
    d.loc[d.index[test], "target"] += 9
    second = run(d, f, 3)
    assert first["rmse"] != second["rmse"]
    for key in ("depths", "weights", "importance", "features", "walk_forward"):
        assert first[key] == second[key]
    assert d.band.iloc[0] == pytest.approx(max(0.2, 0.5 * d.sigma.iloc[0] * np.sqrt(3)))


def test_stale_withheld():
    from datetime import UTC, datetime, timedelta
    from types import SimpleNamespace

    from backend.forecast_api import forecasts

    now = datetime.now(UTC)
    old = SimpleNamespace(
        observed_at=now - timedelta(days=6),
        metrics={"prediction": {"current_price": 1}},
        version="test",
        published_at=now,
    )
    response = forecasts(SimpleNamespace(scalars=lambda q: [old]), limit=1)
    assert response["runs"][0]["stale"]
    assert "prediction" not in response["runs"][0]
