"""Only run on a disposable DB explicitly selected for integration testing."""

import os
import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend import models as m
from backend.main import app
from backend.storage import cache, db

pytestmark = pytest.mark.skipif(
    os.getenv("TV_TEST_DB") != "1",
    reason="requires migrated disposable PostgreSQL and Redis",
)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def asset():
    with Session(db) as s:
        e = m.Exchange(
            code=secrets.token_hex(5), name="Test", timezone="UTC", **m.local("test")
        )
        s.add(e)
        s.flush()
        a = m.Asset(
            symbol=secrets.token_hex(6),
            exchange_id=e.id,
            currency="INR",
            kind="stock",
            name="Test",
            **m.local("test"),
        )
        s.add(a)
        s.commit()
        return a.id


def account(client):
    body = {
        "email": secrets.token_hex(5) + "@example.org",
        "password": secrets.token_urlsafe(),
    }
    url = "/api/v1/auth/"
    r = client.post(url + "register", json=body)
    assert r.status_code == 201, r.text
    assert "password" not in r.text
    with Session(db) as conn:
        user = conn.get(m.User, r.json()["id"])
        assert (
            user.password_hash.startswith("$argon2id$")
            and body["password"] not in user.password_hash
        )
    assert (
        client.post(
            url + "login", json={**body, "password": secrets.token_hex()}
        ).status_code
        == 401
    )
    r = client.post(url + "login", json=body)
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_accounts(client, asset):
    a = account(client)
    b = account(client)
    root = "/api/v1/"
    assert client.get(root + "users/me", headers=a).status_code == 200
    for name, body in [
        ("portfolios", {"name": "demo", "cash": 500, "currency": "INR"}),
        ("watchlists", {"name": "ideas", "asset_id": asset}),
        ("alerts", {"direction": "above", "threshold": 10, "asset_id": asset}),
    ]:
        url = root + name
        assert client.get(url).status_code == 401
        assert (
            client.post(url, headers=a, json={**body, "owner_id": 2}).status_code == 422
        )
        r = client.post(url, headers=a, json=body)
        assert r.status_code == 201, r.text
        item = r.json()
        if name == "portfolios":
            portfolio = item["id"]
        assert client.get(url, headers=b).json()["items"] == []
        key = url + "/" + str(item["id"])
        assert client.get(key, headers=b).status_code == 404
        assert client.delete(key, headers=b).status_code == 404
        if name == "alerts":
            assert client.delete(key, headers=a).status_code == 204
    trade = {
        "asset_id": asset,
        "portfolio_id": portfolio,
        "quantity": 2,
        "price": "200",
        "side": "buy",
    }
    url = root + "paper-trades"
    assert client.post(url, headers=b, json=trade).status_code == 404
    assert client.post(url, headers=a, json=trade).status_code == 201
    assert client.post(url, headers=a, json=trade).status_code == 409
    assert (
        client.get(root + "portfolios", headers=a).json()["items"][0]["cash"]
        == "100.0000000000"
    )
    trade["side"] = "sell"
    assert client.post(url, headers=a, json=trade).status_code == 201
    assert client.post(url, headers=a, json=trade).status_code == 409
    assert client.get(root + "audit-logs?limit=1", headers=a).json()["next_offset"] == 1
    assert client.post(root + "auth/logout", headers=a).status_code == 204
    assert client.get(root + "users/me", headers=a).status_code == 401


def test_catalog(client, asset):
    assert client.get("/api/v1/assets?limit=0").status_code == 422
    assert client.get("/api/v1/assets?start=2026-01-01").status_code == 422
    r = client.get(f"/api/v1/assets/{asset}")
    assert r.status_code == 200
    for key in ["observed_at", "published_at", "available_at", "ingested_at", "source"]:
        assert r.json()[key]
    for path in app.openapi()["paths"]:
        if (
            path.startswith("/api/v1/")
            and "{" not in path
            and not any(
                p.get("required")
                for p in app.openapi()["paths"][path]
                .get("get", {})
                .get("parameters", [])
            )
            and "get" in app.openapi()["paths"][path]
        ):
            assert client.get(path).status_code in [200, 401], path
    assert list(cache.scan_iter("tv:v1:/assets:*"))
    r = client.post(
        "/api/v1/auth/register", json={"email": "invalid", "password": "hidden"}
    )
    assert r.status_code == 422 and "hidden" not in r.text


def test_stream(client, asset):
    a = account(client)
    with client.websocket_connect("/api/v1/ws") as ws:
        ws.send_text(a["Authorization"].split()[1])
        assert ws.receive_json()["type"] == "ready"
        assert (
            client.post(
                "/api/v1/watchlists", json={"name": "x", "asset_id": asset}, headers=a
            ).status_code
            == 201
        )
        event = ws.receive_json()
        if event["type"] == "heartbeat":
            event = ws.receive_json()
        assert event == {"type": "changed", "resource": "watchlists"}
