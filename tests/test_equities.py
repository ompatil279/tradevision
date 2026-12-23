"""Dated issuer tests. All synthetic examples are confined to the test DB."""

import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.disclosures import Filing, store
from backend.fundamentals import PRESETS, assess, technical, valuation
from backend.main import app
from backend.storage import db

AT = datetime(2025, 6, 2, 12, tzinfo=UTC)
DAY = timedelta(days=1)


def filing(what, period, delay=0, **facts):
    return Filing(
        symbol="REVIEW",
        company="Review fixture",
        scope="consolidated",
        industry_type="corporate",
        sector="Test",
        source="Test",
        url="https://example.org/release",
        period_end=period,
        report=what,
        published_at=AT + delay * DAY,
        available_at=AT + delay * DAY,
        facts=facts,
    )


def test_contract():
    for k, v in [("pledged", 110), ("pledged", -1), ("unknown", 42)]:
        with pytest.raises(ValueError):
            filing("ownership", "2025-03-31", **{k: v})
    with pytest.raises(ValueError):
        filing("annual", "2025-12-31", profit=1)
    with pytest.raises(ValueError):
        filing("rating", "2025-01-01", rating="AA")


def test_financial_ratios():
    f = {
        "profit": 20,
        "equity": 100,
        "eps": 2,
        "shares": 10,
        "debt": 20,
        "revenue": 200,
        "operating_profit": 30,
        "cfo": 30,
        "capex": 7,
        "dps": 1,
    }
    prior = {"equity": 60, "debt": 20}
    x = valuation(f, prior, False, 40)
    assert (
        x["pe"],
        x["pb"],
        x["roe"],
        x["roce"],
        x["operating_margin"],
        x["fcf"],
        x["debt_equity"],
        x["dividend_yield"],
    ) == (20, 4, 25, 30, 15, 23, 0.2, 2.5)
    assert valuation(f | {"eps": -1}, prior, False, 40)["pe"] is None
    assert valuation(f | {"equity": 0}, prior, False, 40)["pb"] is None
    assert not {"roce", "fcf", "debt_equity"} & valuation(f, prior, True, 40).keys()


def test_all_presets():
    x = {
        "type": "corporate",
        "metrics": {
            "pe": 10,
            "roe": 21,
            "profit": 10,
            "profit_growth": 16,
            "revenue_growth": 18,
            "debt_equity": 0.2,
            "momentum": 13,
            "rsi": 65,
            "distance_to_high": -1,
            "holding_change": 1,
            "profit_qoq": 1,
            "profit_yoy": 2,
            "revenue_qoq": 3,
            "revenue_yoy": 4,
        },
        "ownership": date(2025, 3, 31),
        "quarter": date(2025, 3, 31),
        "stale": False,
    }
    assess(x, [{"metrics": {"pe": 15}}], AT)
    assert x["screens"] == list(PRESETS)[:-1]
    x["metrics"]["rsi"] = 28
    assess(x, [], AT)
    assert (
        "Oversold quality stocks" in x["screens"]
        and "Undervalued candidates" not in x["screens"]
    )
    x["type"] = "nbfc"
    assess(x, [], AT)
    assert (
        "Low-debt companies" not in x["screens"]
        and "Fundamentally strong stocks" not in x["screens"]
    )
    x["metrics"].update(car=17, nnpa=1)
    assess(x, [], AT)
    assert "Fundamentally strong stocks" in x["screens"]
    assert len(x["assessments"]) == 9


def test_price_alignment(monkeypatch):
    monkeypatch.setenv("MARKET_HOLIDAYS", "{}")
    dates = [AT - i * DAY for i in reversed(range(41)) if (AT - i * DAY).weekday() < 5]
    bars = [
        SimpleNamespace(
            source="history",
            observed_at=t,
            open=100 + i,
            close=100 + i,
            high=101 + i,
            low=99 + i,
            volume=1000,
            adjusted_close=None,
        )
        for i, t in enumerate(dates)
    ]
    v, _ = technical(bars, "NSE", AT)
    assert v["rsi"] == 100
    assert v["momentum"] == pytest.approx(100 * (bars[-1].close / bars[-21].close - 1))
    assert not technical(bars, "NSE", AT + 7 * DAY)[0]
    bars.pop(-3)
    assert "rsi" not in technical(bars, "NSE", AT)[0]


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="disposable database")
def test_public_and_revision_cutoffs():
    reports = [
        Filing.model_validate_json(s)
        for s in Path("backend/issuer_reports.jsonl").read_text().splitlines()
    ]
    snapshots = [
        filing("annual", "2025-03-31", profit=10, eps=5),
        filing("annual", "2025-03-31", 2, profit=12, eps=6),
        filing("estimate", "2025-03-31", -2, expected_eps=2),
        filing("estimate", "2025-03-31", 1, expected_eps=4),
        filing("quarter", "2025-03-31", profit=5, eps=3),
        filing("quarter", "2025-03-31", 2, profit=6, eps=4),
        filing("ownership", "2024-12-31", -3, institutional=20),
        filing("ownership", "2025-03-31", institutional=22, pledged=4, promoter=50),
        filing(
            "rating", "2025-05-01", 1, rating="AA", previous_rating="A", agency="Test"
        ),
    ]
    with Session(db) as c:
        assert store(c, reports + snapshots) == len(reports + snapshots)
        assert store(c, reports) == 0
    with TestClient(app) as client:

        def screen(at=AT, **params):
            response = client.get(
                "/api/v1/equities/screen", params={"as_of": at.isoformat(), **params}
            )
            assert response.status_code == 200, response.text
            return response.json()["items"]

        assert not screen(AT - DAY, q="REVIEW")
        first = screen(q="REVIEW")[0]
        assert first["metrics"]["profit"] == 10
        assert first["metrics"]["holding_change"] == 2
        later = screen(AT + 3 * DAY, q="REVIEW")[0]
        assert later["metrics"]["profit"] == 12 and later["metrics"]["surprise"] == 50
        path = f"/api/v1/equities/{first['id']}"
        history = client.get(path, params={"as_of": AT.isoformat()}).json()["history"]
        assert not any(r["report"] == "rating" for r in history)
        assert (
            client.get(path, params={"as_of": (AT - DAY).isoformat()}).status_code
            == 404
        )
        final = datetime(2026, 11, 1, tzinfo=UTC)
        assert not screen(
            final, rule=["roe:min:35", "roe:max:40"], sector="IT services"
        )
        tcs = screen(final, rule=["roe:min:35"], sector="IT services")[0]
        assert (
            tcs["symbol"] == "TCS"
            and tcs["exchange"] == "NSE"
            and len(tcs["peer_ids"]) == 1
        )
        assert (
            screen(final, preset="Improving quarterly performance")[0]["symbol"]
            == "ICICIBANK"
        )
        assert screen(final, q="ICICI")[0]["metrics"]["nim"] == 4.18
        assert client.get("/api/v1/equities/screen?rule=roe:min:nan").status_code == 422


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="disposable database")
def test_price_and_news_do_not_leak():
    from sqlalchemy import select

    from backend import models as m
    from backend.equity_api import detail

    release = filing("annual", "2025-03-31", profit=10, eps=5, shares=2, equity=40)
    with Session(db) as c:
        store(
            c,
            [
                release.model_copy(
                    update={"symbol": "TIMETEST", "company": "Timed fixture"}
                )
            ],
        )
        key = c.scalar(select(m.Asset.id).filter_by(symbol="TIMETEST"))
        stamps = {"published_at": AT, "observed_at": AT, "available_at": AT}
        for source, mode, price in [
            ("timed-test", "eod", 100),
            ("zz-simulated", "simulated", 500),
        ]:
            c.add(
                m.Provider(
                    name=source, source=source, mode=mode, requires_key=False, **stamps
                )
            )
            c.add(
                m.HistoricalPrice(
                    asset_id=key,
                    source=source,
                    timeframe="1d",
                    open=price,
                    high=price,
                    low=price,
                    close=price,
                    **stamps,
                )
            )
        c.add(
            m.HistoricalPrice(
                asset_id=key,
                source="timed-test",
                timeframe="1d",
                open=125,
                high=125,
                low=125,
                close=125,
                observed_at=AT,
                published_at=AT + DAY,
                available_at=AT + DAY,
            )
        )
        c.add(
            m.Article(
                title="Fixture",
                url="https://example.org/story",
                source="test",
                ingested_at=AT + DAY,
                intelligence={"companies": ["Timed fixture"]},
                **stamps,
            )
        )
        c.flush()
        before = detail(key, c, AT)
        assert before["news"] == []
        assert before["company"]["metrics"]["pe"] == 20
        after = detail(key, c, AT + DAY)
        assert after["news"][0]["title"] == "Fixture"
        assert after["company"]["metrics"]["pe"] == 25
        assert after["company"]["metrics"]["pb"] == 6.25
        assert detail(key, c, AT + 7 * DAY)["company"]["metrics"]["pe"] is None
