import os
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend import models as m
from backend.global_data import IST
from backend.main import app
from backend.paper import (
    Ticket,
    book,
    checkpoint,
    execution,
    message,
    process,
    size,
    submit,
    summary,
)
from backend.paper_market import auto, watch
from backend.paper_worker import relay, schedule
from backend.storage import db

T = datetime(2026, 12, 21, 9, 15, tzinfo=IST)
H = {"1": {i: 100 + i % 3 for i in range(40)}}
BUY = {"asset": 1, "kind": "market", "side": "buy", "qty": 10, "stop": 95}
BAR = {
    "start": T,
    "end": T + timedelta(minutes=1),
    "known": T + timedelta(minutes=2),
    "open": 100,
    "low": 98,
    "high": 103,
    "close": 101,
    "volume": 5000,
}


def initial(**changes):
    b = book(100000, "tape", "1m", T - timedelta(hours=1))
    checkpoint(b, T)
    submit(b, Ticket(**{**BUY, **changes}), "TCS", T - timedelta(seconds=1))
    return b


def tick(b, **changes):
    process(b, "1", {**BAR, **changes}, H, "IT")


@pytest.mark.parametrize(
    "kind,side,level,expected",
    [
        ("market", "buy", None, 100.05),
        ("market", "sell", None, 99.95),
        ("limit", "buy", 99, 99),
        ("limit", "buy", 97, None),
        ("limit", "sell", 102, 102),
        ("limit", "sell", 104, None),
        ("stop", "sell", 99, 98.95),
        ("stop", "sell", 101, 99.95),
        ("target", "sell", 99, 99.95),
        ("target", "sell", 103, 103),
    ],
)
def test_order_types(kind, side, level, expected):
    result = execution({"side": side, "kind": kind, "price": level}, BAR, 5)
    assert (result[0] if result else None) == expected


def test_roundtrip():
    b = initial()
    tick(b)
    assert b["cash"] == 98998.50 and summary(b)["unrealised"] == 8.5
    with pytest.raises(ValueError):
        submit(b, Ticket(asset=1, kind="market", side="sell", qty=11), "TCS", T)
    for n, q in enumerate((4, 6), 1):
        submit(
            b,
            Ticket(asset=1, kind="market", side="sell", qty=q),
            "TCS",
            T + timedelta(minutes=n),
        )
        tick(
            b,
            start=T + timedelta(minutes=n + 1),
            open=110,
            low=109,
            high=111,
            close=110,
        )
    assert not b["positions"]
    assert b["realised"] == round(b["cash"] - 100000, 2)
    assert b["fees"] == 2.1
    assert summary(b)["unrealised"] == 0


@pytest.mark.parametrize("low,kind,price", [(93, "stop", 94.95), (96, "target", 105)])
def test_brackets(low, kind, price):
    b = initial(target=105)
    tick(b)
    tick(b, start=T + timedelta(minutes=2), high=107, low=low)
    assert b["orders"][-1]["kind"] == kind and b["orders"][-1]["fill"] == price
    assert not b["positions"]


def test_time_liquidity_suspension():
    b = initial()
    tick(b, volume=0)
    tick(b, start=T - timedelta(seconds=1))
    b["controls"]["suspended"] = True
    tick(b)
    assert not b["positions"] and b["blocked"]
    with pytest.raises(ValueError):
        submit(b, Ticket(**BUY), "TCS", T)


def test_limits():
    b = initial()

    def capacity():
        return size(b, "1", "IT", 100, 95, H)

    assert capacity() == (190, "Risk per trade")
    b["controls"]["sector_pct"] = 1
    assert capacity() == (9, "Sector exposure")
    b["controls"]["volatility_pct"] = 2
    assert capacity() == (0, "Volatility limit")
    b["controls"]["volatility_pct"] = 60
    b["positions"]["2"] = {"mark": 100, "qty": 1, "basis": 100, "sector": "IT"}
    assert capacity()[0] == 0
    assert size(b, "1", "IT", 100, 95, {**H, "2": H["1"]}) == (0, "Correlation limit")
    b["positions"].clear()
    b["cash"] = 96000
    assert checkpoint(b, T) == "Daily loss limit"
    b["cash"] = 100000
    assert checkpoint(b, T) == "Daily loss limit"
    assert not checkpoint(b, T + timedelta(days=1))
    b["cash"] = 90000
    assert checkpoint(b, T + timedelta(days=1)) == "Maximum drawdown"
    tick(b)
    assert not b["positions"]


@pytest.mark.parametrize(
    "kind,price",
    [("Movement", 105), ("Support", 99), ("Resistance", 101), ("Breakout", 101)],
)
def test_alerts(kind, price):
    b = initial()
    b["rules"] = [
        {
            "asset": 1,
            "kind": kind,
            "created": b["created"],
            "symbol": "TCS",
            "level": 100 if kind != "Movement" else 3,
            "values": [100] * 20,
        }
    ]
    watch(b, "1", {**BAR, "close": price})
    assert b["messages"][0]["kind"] == kind


def test_schedule_consent(monkeypatch):
    assert schedule(T) == "Market"
    assert schedule(T.replace(hour=8, minute=0)) == "Pre-market intelligence"
    assert schedule(T.replace(hour=15, minute=45)) == "Daily performance"
    assert schedule(T - timedelta(days=1)) == "Weekly outlook"
    monkeypatch.setenv("MARKET_HOLIDAYS", '{"NSE":["2026-12-21"]}')
    assert schedule(T) is None
    b = initial()
    message(b, "Controls", "off", T)
    b["controls"]["email"] = True
    message(b, "Controls", "on", T)
    monkeypatch.setenv("PAPER_NOTIFY_OWNER", "1")
    assert not relay(b, 2, T)
    assert relay(b, 1, T) == [(2, "email", "Controls")]
    assert not relay(b, 1, T)


def test_auto(monkeypatch):
    b = book(100000, "tape", "1m", T)
    b["controls"].update(automation=1, horizon=1)
    row = SimpleNamespace(
        id=1,
        version="v",
        published_at=T,
        observed_at=T,
        metrics={"summary": {"source": "tape", "status": "Experimental"}},
    )
    args = (
        SimpleNamespace(scalar=lambda _: row),
        b,
        {1: SimpleNamespace(id=1, symbol="TCS")},
        T,
    )
    auto(*args)
    assert not b["orders"]
    row.metrics["summary"]["status"] = "Validated"
    monkeypatch.setattr(
        "backend.decision_api.research",
        lambda *_: {
            "setup": {"entry": [99, 101], "exit": [110, 115], "stop": 95},
            "version": "v",
            "fresh": True,
            "classification": "Bullish",
            "as_of": T,
        },
    )
    auto(*args)
    auto(*args)
    tick(b)
    assert len(b["orders"]) == 1 and not b["positions"]
    tick(b, start=T + timedelta(minutes=1), volume=100000)
    assert b["positions"]["1"]["qty"] > 0


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="Disposable database")
def test_paper_api():
    from tests.test_api import account

    with TestClient(app) as client:
        a, b = account(client), account(client)
        url = "/api/v1/paper"
        assert client.get(url).status_code == 401
        with Session(db) as conn, conn.begin():
            conn.add(
                m.Provider(
                    name="testpaper", mode="eod", requires_key=False, **m.local()
                )
            )
            ex = conn.query(m.Exchange).filter_by(code="NSE").first()
            if not ex:
                ex = m.Exchange(
                    code="NSE", name="test", timezone="Asia/Kolkata", **m.local()
                )
                conn.add(ex)
                conn.flush()
            asset = m.Asset(
                exchange_id=ex.id,
                symbol="TESTPAPER",
                kind="equity",
                name="Test Paper",
                currency="INR",
                **m.local(),
            )
            conn.add(asset)
            conn.flush()
            key = asset.id

        def act(**obj):
            return client.post(url + "/command", headers=a, json=obj)

        start = client.post(url + "/open", headers=a, json={"source": "testpaper"})
        assert start.status_code == 201 and start.json()["capital"] == 100000
        assert client.get(url, headers=b).json()["book"] is None
        req = {**BUY, "asset": key}
        assert act(action="order", **req).json()["orders"][0]["status"] == "open"
        assert act(action="cancel", id=1).json()["orders"][0]["status"] == "cancelled"
        assert act(action="journal", text="private", order=1).status_code == 200
        from sqlalchemy import text
        from sqlalchemy.exc import DBAPIError

        owner = client.get("/api/v1/users/me", headers=a).json()["id"]
        with Session(db) as conn, pytest.raises(DBAPIError, match="immutable"):
            conn.execute(
                text(
                    "UPDATE paper_books SET state=jsonb_set(state,'{orders}','[]') WHERE owner_id=:owner"
                ),
                {"owner": owner},
            )
        assert act(action="watch", asset=key, kind="Breakout").status_code == 200
        assert act(action="controls", controls={"suspended": True}).status_code == 200
        assert act(action="order", **req).status_code == 409
        assert act(action="order", owner_id=2, **req).status_code == 422
        assert "private" not in client.get(url, headers=b).text


def test_open_sale_before_intrabar_low():
    b = initial()
    tick(b)
    submit(
        b,
        Ticket(asset=1, side="sell", kind="market", qty=10),
        "TCS",
        T + timedelta(minutes=2),
    )
    tick(b, start=T + timedelta(minutes=3), low=81)
    assert b["orders"][-1]["fill"] == 99.95


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="Disposable database")
def test_tape_and_reports():
    from backend.paper_market import sync
    from backend.paper_worker import report

    with Session(db) as conn:
        ex = conn.query(m.Exchange).filter_by(code="NSE").first()
        if not ex:
            ex = m.Exchange(
                code="NSE", name="Fixture", timezone="Asia/Kolkata", **m.local()
            )
            conn.add(ex)
            conn.flush()
        asset = m.Asset(
            exchange_id=ex.id,
            symbol="TAPE15",
            kind="equity",
            name="Fixture",
            currency="INR",
            **m.local(),
        )
        conn.add(asset)
        conn.flush()
        for i in range(50):
            end = (T - timedelta(days=i)).replace(hour=15, minute=30)
            if end.weekday() > 4:
                continue
            known = end + timedelta(minutes=5)
            conn.add(
                m.HistoricalPrice(
                    asset_id=asset.id,
                    timeframe="1d",
                    source="test-tape",
                    observed_at=end,
                    published_at=end,
                    available_at=known,
                    ingested_at=known,
                    open=100,
                    low=98,
                    high=104,
                    close=100 + i % 3,
                    volume=15000,
                )
            )
        conn.flush()
        before = T - timedelta(minutes=1)
        b = book(100000, "test-tape", "1d", before)
        submit(b, Ticket(**{**BUY, "asset": asset.id}), asset.symbol, before)
        sync(conn, b, T.replace(hour=15, minute=31))
        assert not b["positions"]
        after = T.replace(hour=15, minute=45)
        sync(conn, b, after)
        sync(conn, b, after)
        assert b["cash"] == 98998.50 and len(b["orders"]) == 1
        for slot in ("Daily performance", "Pre-market intelligence", "Weekly outlook"):
            for _ in range(2):
                report(conn, b, after, slot)
        assert len(b["reports"]) == 3


def test_notification_transports(monkeypatch):
    from unittest.mock import MagicMock

    from backend import paper_worker as worker

    for k in (
        "BOT_TOKEN",
        "CHAT_ID",
        "SMTP_HOST",
        "SMTP_USER",
        "EMAIL_TO",
        "SMTP_PASSWORD",
    ):
        monkeypatch.setenv("PAPER_" + k, "fixture@example.org")
    http = MagicMock()
    smtp = MagicMock()
    monkeypatch.setattr(worker.httpx, "post", http)
    monkeypatch.setattr(worker.smtplib, "SMTP_SSL", smtp)
    worker.deliver("telegram", "Fill")
    assert (
        http.call_args.kwargs["json"]["text"]
        == "TradeVision · Fill. Open your private paper dashboard for details."
    )
    worker.deliver("email", "Daily performance")
    msg = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
    assert "Daily performance" in msg.get_content()


def test_manual_stop_and_cash():
    b = initial()
    tick(b)
    submit(
        b,
        Ticket(asset=1, side="sell", kind="stop", price=99, qty=10),
        "TCS",
        T + timedelta(minutes=1),
    )
    tick(b, start=T + timedelta(minutes=2), volume=0)
    assert b["orders"][-1]["kind"] == "market"
    tick(b, start=T + timedelta(minutes=3))
    assert not b["positions"]
    b = initial()
    b["controls"].update(risk_pct=100, sector_pct=100)
    b["positions"]["2"] = {"mark": 100, "qty": 50, "basis": 5000, "sector": "Transport"}
    b["cash"] = 100
    assert size(
        b, "1", "IT", 100, 95, {**H, "2": {i: 100 - i % 3 for i in range(40)}}
    ) == (0, "Cash")


@pytest.mark.skipif(os.getenv("TV_TEST_DB") != "1", reason="Disposable database")
def test_worker_and_copilot(monkeypatch):
    from backend import paper_worker
    from tests.test_api import account

    with TestClient(app) as client:
        a = account(client)
        ident = client.get("/api/v1/users/me", headers=a).json()["id"]
        assert (
            client.post(
                "/api/v1/paper/open", headers=a, json={"capital": 50000}
            ).status_code
            == 201
        )
        monkeypatch.setattr(paper_worker, "schedule", lambda _: "Daily performance")
        paper_worker.run(ident)
        paper_worker.run(ident)
        state = client.get("/api/v1/paper", headers=a).json()["book"]
        assert len(state["reports"]) == 1 and state["messages"][0]["channels"] == []
        assert (
            "50,000"
            in client.post(
                "/api/v1/copilot/ask", headers=a, json={"question": "my portfolio"}
            ).text
        )


def test_reconciliation():
    from backend.paper import reconcile

    b = initial()
    tick(b)
    reconcile(b)
    tick(b, start=T + timedelta(minutes=2), low=90)
    reconcile(b)
    b["cash"] += 0.01
    with pytest.raises(ValueError, match="reconciliation"):
        reconcile(b)
