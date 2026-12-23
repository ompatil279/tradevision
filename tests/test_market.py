import os
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.feeds import Candle, CSVFeed, Product
from backend.ingest import sync
from backend.main import app
from backend.storage import db


def test_bad_bar():
    t = datetime.now(UTC)
    with pytest.raises(ValidationError):
        Candle(
            observed_at=t,
            published_at=t,
            available_at=t,
            open=10,
            high=8,
            low=5,
            close=9,
        )


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="Disposable DB required")
def test_ingestion(tmp_path, monkeypatch):
    path = tmp_path / "quotes.csv"
    path.write_text("""observed_at,published_at,available_at,open,high,low,close,volume,adjusted_close
2025-01-02T10:00Z,2025-01-02T10:01Z,2025-01-02T10:02Z,90,110,89,100,1200,50
2025-01-02T10:00Z,2025-01-02T10:01Z,2025-01-02T10:02Z,90,110,89,100,1200,50
2025-01-02T10:00Z,2025-01-06T10:01Z,2025-01-06T10:02Z,90,110,89,104,1200,52
2025-01-06T10:00Z,2025-01-06T10:01Z,2025-01-06T10:02Z,106,111,104,108,1300,54
""")
    product = Product(
        exchange="NSE",
        symbol="TEST",
        currency="INR",
        kind="equity",
        timezone="Asia/Kolkata",
    )
    feed = CSVFeed(path, "fixture", "simulated")
    with Session(db) as s:
        r = sync(s, feed, product, date(2025, 1, 1), date(2025, 1, 7))
        assert r["inserted"] == 3
        s.commit()
        assert (
            sync(s, feed, product, date(2025, 1, 1), date(2025, 1, 7))["inserted"] == 0
        )
    with TestClient(app) as client:
        root = "/api/v1/market/"
        assert client.get(root + "coverage?q=TEST").json()["items"][0]["count"] == 2
        path = root + "series?source=fixture&asset_id=" + str(r["asset_id"])
        before = client.get(path + "&as_of=2025-01-04T00:00:00Z").json()
        assert before["latest"]["close"] == 100
        after = client.get(path).json()
        assert after["bars"][0]["close"] == 104 and after["suspected_gaps"] == 1
        monkeypatch.setenv("MARKET_HOLIDAYS", '{"NSE":["2025-01-03"]}')
        adjusted = client.get(path + "&basis=adjusted").json()
        assert adjusted["suspected_gaps"] == 0
        assert adjusted["bars"][0]["close"] == 52
        assert client.get(path + "&timeframe=1mo").json()["latest"]["volume"] == 2500
        assert client.get(path + "&as_of=2099-01-01T00:00:00Z").status_code == 422
        study = client.get(
            path.replace("/series?", "/technical?") + "&as_of=2025-01-04T00:00:00Z"
        ).json()
        assert study["analysis"]["bars_used"] == 1
        assert study["latest"]["close"] == 100 and study["analysis"]["score"] is None
        assert study["comparison"]["1mo"]["count"] == 0


def test_kite_contract(monkeypatch):
    from backend import feeds

    class Recorded:
        def json(self):
            return {
                "data": {
                    "candles": [["2025-01-02T09:15:00+0530", 100, 110, 95, 101, 10]]
                }
            }

    def offline(url, params, headers):
        assert url.endswith("/123/5minute")
        return Recorded()

    monkeypatch.setattr(feeds, "request", offline)
    monkeypatch.setenv("KITE_API_KEY", os.urandom(8).hex())
    monkeypatch.setenv("KITE_ACCESS_TOKEN", os.urandom(8).hex())
    product = Product(
        exchange="NSE",
        symbol="TEST",
        currency="INR",
        kind="index",
        timezone="Asia/Kolkata",
        timeframe="5m",
    )
    bar = feeds.Kite(123).history(product, date(2025, 1, 2), date(2025, 1, 2))[0]
    assert bar.observed_at.isoformat() == "2025-01-02T09:20:00+05:30"
    assert bar.available_at >= bar.observed_at


@pytest.mark.parametrize("field", ["low", "volume", "adjusted_close"])
def test_reject_precision_loss(field):
    stamp = datetime(2025, 1, 1, tzinfo=UTC)
    fields = {
        "open": 1,
        "high": 1,
        "low": 1,
        "close": 1,
        "published_at": stamp,
        "available_at": stamp,
        "observed_at": stamp,
    }
    fields[field] = "0.00000000001"
    with pytest.raises(ValidationError):
        Candle(**fields)
