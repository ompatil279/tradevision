"""Synthetic unit and database fixtures. No production events or prices."""

import os
from datetime import UTC, datetime, timedelta
from math import exp

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend import models as m
from backend.geo_api import contribution, latest, risk, similarity
from backend.geo_features import RULES, Embedder, countries, detect, features
from backend.geo_ingest import Evidence, load, notices, scan
from backend.geo_study import HORIZONS, Close, Series, stats, study, window
from backend.main import app
from backend.storage import db

DAY = timedelta(days=1)
NOW = datetime(2025, 9, 1, 12, tzinfo=UTC)


def stub(text):
    return np.eye(1, 384, dtype=np.float32)[0]


def test_all_categories_and_phases():
    tests = [
        "trade war",
        "import tariffs",
        "sanctions",
        "trade agreement",
        "oil production cut",
        "port closure",
        "supply chain disruption",
        "bank run",
        "invasion",
        "border tensions",
        "coup",
        "election",
        "earthquake",
        "pandemic",
        "tax reform",
    ]
    assert [detect(s) for s in tests] == list(RULES)
    assert countries("India and Japan") == ["India", "Japan"]
    for text, phase in [
        ("invasion", "Escalating"),
        ("ceasefire", "De-escalating"),
        ("unconfirmed invasion", "Unclear"),
    ]:
        info = features(text, "", "Military conflict", stub)[1]
        assert info["phase"] == phase
        assert 1 <= info["severity"] <= 5
        assert "Gold" in info["commodities"] and "HAL" in info["stocks"]
    assert (
        next(
            iter(
                notices(
                    {
                        "results": [
                            {
                                "title": "Tariff notice",
                                "abstract": "",
                                "publication_date": "2024-01-01",
                                "html_url": "https://example.org/test",
                                "document_number": "1",
                            }
                        ]
                    }
                )
            )
        )
        .available_at.astimezone(UTC)
        .hour
        == 4
    )


def test_decay_duplicates_and_prior_visibility():
    event = {
        "category": "Tariffs",
        "countries": ["India"],
        "phase": "Escalating",
        "episode": "e",
        "severity": 4,
        "reliability": 0.8,
        "at": NOW - 7 * DAY,
        "available": NOW - DAY,
        "published": NOW - 6 * DAY,
    }
    assert contribution(event, NOW) == pytest.approx(0.8 * 0.8 * 1.3 / 2)
    assert risk([], NOW) is None
    w = 0.8 * 0.8 * 1.3 / 2
    assert risk([event, event], NOW) == round(100 * (1 - exp(-w / (1 + w / 2) / 5)), 2)
    assert risk([dict(event, countries=[str(i)]) for i in range(200)], NOW) < 33
    assert latest([event], NOW - 2 * DAY) == []
    update = dict(event, published=NOW, phase="De-escalating", available=NOW)
    assert latest([event, update], NOW) == [update]
    assert latest([event, update], NOW - DAY) == [event]
    assert risk([update], NOW) < risk([event], NOW)
    assert similarity(event, event, 1) == 1
    assert similarity(event, update, 1) == 0.95


def evidence(t, name):
    return {
        "title": "Test tariff hike on imports",
        "category": "Tariffs",
        "source": "Fixture",
        "url": "https://example.org/" + name,
        "observed_at": t,
        "published_at": t,
        "available_at": t,
        "reliability": 0.9,
        "countries": ["India"],
    }


def test_reject_hindsight_and_unsafe_links():
    fields = evidence(NOW, "x")
    with pytest.raises(ValidationError):
        Evidence(
            **fields,
            expectation={"text": "test", "url": fields["url"], "available_at": NOW},
        )
    with pytest.raises(ValidationError):
        Evidence(**(fields | {"url": "javascript:alert()"}))


def sample(rate):
    dates = [
        NOW - i * DAY for i in reversed(range(1, 360)) if (NOW - i * DAY).weekday() < 5
    ]
    return Series(
        "test",
        "NSE",
        "UTC",
        [Close(d, d, 100 * (1 + rate) ** i) for i, d in enumerate(dates)],
    )


@pytest.mark.parametrize("h", HORIZONS)
def test_returns_benchmark_and_gaps(h):
    data = sample(0.003)
    at = data.rows[80].at + timedelta(minutes=1)
    result = window(data, at, h, sample(0.001))
    assert result["raw"] == pytest.approx(100 * (1.003**h - 1))
    assert result["excess"] == pytest.approx(100 * (1.003**h - 1.001**h))
    assert window(data, at, h)["excess"] == pytest.approx(0, abs=1e-9)
    assert window(data, NOW, h) is None
    data.rows.pop(81)
    assert window(data, at, h) is None


def test_overlap_and_bootstrap():
    series = sample(0.01)
    history = [
        {"id": i, "at": series.rows[i].at + timedelta(hours=1)} for i in [10, 12, 50]
    ]
    cells = study(["GOLD"], history, {"GOLD": series})[0]["cells"]
    assert cells[1]["raw"]["n"] == 3
    assert cells[7]["raw"]["n"] == 2 and cells[7]["overlap"] == 1
    assert cells[7]["excess"]["n"] == 0 and cells[7]["raw"]["ci"] is None
    assert stats([])["median"] is None
    summary = stats([-2, -1, 0, 1, 2])
    assert summary == stats([-2, -1, 0, 1, 2])
    assert (
        summary["median"] == 0
        and summary["iqr"] == 2
        and summary["ci"][0] < 0 < summary["ci"][1]
    )


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="Disposable database only")
def test_pgvector_and_cutoffs():
    data = sample(0.01)
    past = data.rows[100].at + timedelta(hours=1)
    focus = data.rows[120].at + timedelta(hours=1)
    archive = [
        Evidence(**evidence(past, "old")),
        Evidence(**evidence(focus, "focus")),
        Evidence(**(evidence(past, "late") | {"available_at": focus + DAY})),
    ]
    with Session(db) as conn:
        assert load(conn, archive, stub, "archive") == 3
        assert load(conn, archive, stub, "archive") == 0
        for row in data.rows[85:130]:
            conn.add(
                m.GlobalObservation(
                    series="NIFTY",
                    source="Fixture",
                    unit="points",
                    timing="exact",
                    value=row.value,
                    observed_at=row.at,
                    published_at=row.at,
                    available_at=row.at,
                )
            )
        conn.add(
            m.Article(
                title="Fixture military invasion",
                url="https://example.org/news",
                source="test",
                intelligence={"source_reliability": 0.9},
                published_at=NOW,
                available_at=NOW,
                observed_at=NOW,
            )
        )
        conn.commit()
        assert scan(conn, stub) == 1
        assert scan(conn, stub) == 0
    with TestClient(app) as client:
        params = {"as_of": focus.isoformat()}
        view = client.get("/api/v1/geo/overview", params=params).json()
        assert len(view["timeline"]) == 30
        key = view["events"][0]["id"]
        assert key in view["alerts"]
        path = f"/api/v1/geo/events/{key}"
        assert client.get(path, params={"as_of": past.isoformat()}).status_code == 404
        result = client.get(path, params=params).json()
        assert result["eligible"] == 1 and result["matches"][0][
            "cosine"
        ] == pytest.approx(1)
        cells = result["matrix"][0]["cells"]
        assert cells["7"]["raw"]["median"] == pytest.approx(
            100 * (1.01**7 - 1), abs=0.0001
        )
        assert cells["7"]["excess"]["n"] == 0
        assert cells["30"]["raw"]["n"] == 0
        assert cells["7"]["observed"] is None
        after = client.get(path).json()["matrix"][0]["cells"]["7"]
        assert after["observed"]["raw"] == pytest.approx(100 * (1.01**7 - 1))
        assert after["raw"] == cells["7"]["raw"]


@pytest.mark.skipif(
    os.getenv("TV_TEST_MINILM") != "1", reason="Requires pinned weights"
)
def test_real_embedding():
    f = Embedder()
    a = f("Import tariffs increased on steel")
    b = f("Higher tariffs on steel imports")
    c = f("Coastal earthquake damages port infrastructure")
    assert a.shape == (384,) and np.linalg.norm(a) == pytest.approx(1)
    assert a @ b > a @ c


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="Disposable database only")
def test_complete_asset_panel():
    from backend.geo_study import BASE, prices

    levels = sample(0.001)
    symbols = [*BASE, "NIFTY 500", "NIFTY IT"]
    with Session(db) as conn:
        market = m.Exchange(code="TESTGEO", name="Test", timezone="UTC", **m.local())
        provider = m.Provider(
            name="geo-fixture", mode="eod", requires_key=False, **m.local()
        )
        conn.add_all([market, provider])
        conn.flush()
        for index, symbol in enumerate(symbols):
            asset = m.Asset(
                symbol=symbol,
                name=symbol,
                kind="index",
                currency="INR",
                exchange_id=market.id,
                **m.local(),
            )
            conn.add(asset)
            conn.flush()
            for i, point in enumerate(levels.rows[:170]):
                value = 100 + (index + 1) * i
                conn.add(
                    m.HistoricalPrice(
                        open=value,
                        close=value,
                        high=value,
                        low=value,
                        source=provider.name,
                        asset_id=asset.id,
                        timeframe="1d",
                        observed_at=point.at,
                        published_at=point.at,
                        available_at=point.at,
                    )
                )
        conn.flush()
        panel = prices(conn, NOW, set(symbols))
        assert all(len(panel[s].rows) == 170 for s in symbols)
        history = [{"at": levels.rows[65].at + timedelta(hours=1), "id": 1}]
        matrix = study([*BASE, "NIFTY IT"], history, panel)
        for entry in matrix:
            for h in HORIZONS:
                cell = entry["cells"][h]
                assert cell["raw"]["n"] == cell["excess"]["n"] == 1
        assert matrix[0]["cells"][90]["raw"]["median"] == pytest.approx(
            100 * 90 / 165, abs=0.0001
        )
        assert matrix[-1]["cells"][3]["excess"]["median"] == pytest.approx(
            100 * (27 / 685 - 3 / 165), abs=0.0001
        )
        conn.rollback()
