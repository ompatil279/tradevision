"""IST scheduler and explicit opt-in notification relay for paper accounts."""

import logging
import os
import smtplib
import ssl
import time
from copy import deepcopy
from datetime import datetime, timedelta
from email.message import EmailMessage

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import global_api, news
from . import models as m
from .global_data import IST
from .market import holidays, session_status
from .paper import checkpoint, message, summary
from .paper_api import locked, save
from .paper_market import auto, available, snapshot, sync, universe
from .storage import db

log = logging.getLogger(__name__)


def schedule(at):
    t = at.astimezone(IST)
    if t.weekday() >= 5:
        return "Weekly outlook" if t.weekday() == 6 and t.hour >= 8 else None
    if t.date() in holidays("NSE"):
        return None
    if (t.hour, t.minute) >= (15, 45):
        return "Daily performance"
    if 8 <= t.hour and (t.hour, t.minute) < (9, 15):
        return "Pre-market intelligence"
    if session_status("NSE", t) == "scheduled open":
        return "Market"
    return None


def report(conn, b, at, slot):
    key = slot + " " + at.astimezone(IST).date().isoformat()
    if key in b["reports"]:
        return
    if slot == "Daily performance":
        snapshot(conn, b, at)
        s = summary(b)
        stale = [
            p["symbol"]
            for p in b["positions"].values()
            if p.get("marked", "")[:10] != at.astimezone(IST).date().isoformat()
        ]
        text = f"INR {s['equity']:,.2f} marked equity · day {s['daily']:+,.2f} · realised to date {b['realised']:+,.2f} · open {s['unrealised']:+,.2f} · drawdown {s['drawdown']:.2f}% · {b['source']}."
        if stale:
            text += " Missing today's marks for " + ", ".join(stale)
    else:
        data = global_api.report(conn, focus="SPX", mode="stored")
        text = " ".join(data["report"])
        if slot == "Weekly outlook":
            upcoming = [
                r
                for r in data["calendar"]
                if r["scheduled"] and at < r["time"] <= at + timedelta(days=7)
            ]
            text += " Next seven days · " + (
                ", ".join(
                    f"{r['key']} {r['time'].astimezone(IST):%a %H:%M} IST"
                    for r in upcoming
                )
                or "no covered releases"
            )
    message(b, slot, text, at)
    b["reports"].append(key)


def events(conn, b, at):
    since = max(
        datetime.fromisoformat(b.get("last_scan", b["created"])), at - timedelta(days=4)
    )
    for r in news.intelligence(conn, at)["stories"]:
        if r["breaking"] and r["available_at"] > since:
            message(
                b,
                "Breaking news",
                r["source"] + " · " + r["title"],
                at,
                "news" + str(r["id"]),
            )
    for table, label in [
        (m.Event, "Geopolitics"),
        (m.ModelVersion, "Prediction change"),
    ]:
        for row in conn.scalars(
            select(table)
            .where(*available(table, at), table.available_at > since)
            .order_by(table.available_at)
        ):
            if table == m.Event:
                text = f"{row.source} · {row.region} · {row.severity} · {row.description[:250]}"
            elif row.source == "tv11" and row.metrics.get("prediction"):
                text = f"{row.name} · experimental update {row.version} · expected return {row.metrics['prediction']['expected_return']:+.2f}%"
            else:
                continue
            message(b, label, text, at, label + str(row.id))
    b["last_scan"] = at.isoformat()


def deliver(channel, kind):
    # External transports carry no prices, holdings, article text or account identifiers.
    text = f"TradeVision · {kind}. Open your private paper dashboard for details."
    if channel == "telegram":
        response = httpx.post(
            "https://api.telegram.org/bot"
            + os.environ["PAPER_BOT_TOKEN"]
            + "/sendMessage",
            json={"chat_id": os.environ["PAPER_CHAT_ID"], "text": text},
            timeout=5,
        )
        response.raise_for_status()
    elif channel == "email":
        mail = EmailMessage()
        mail["Subject"] = "TradeVision paper update"
        mail["From"] = os.environ["PAPER_SMTP_USER"]
        mail["To"] = os.environ["PAPER_EMAIL_TO"]
        mail.set_content(text)
        with smtplib.SMTP_SSL(
            os.environ["PAPER_SMTP_HOST"],
            465,
            context=ssl.create_default_context(),
            timeout=5,
        ) as client:
            client.login(
                os.environ["PAPER_SMTP_USER"], os.environ["PAPER_SMTP_PASSWORD"]
            )
            client.send_message(mail)


def relay(b, owner, now):
    if str(owner) != os.getenv("PAPER_NOTIFY_OWNER"):
        return []
    todo = []
    for e in reversed(b["messages"]):
        if now - datetime.fromisoformat(e["at"]) > timedelta(hours=1):
            continue
        for ch in e["channels"]:
            if ch != "browser" and ch not in e["delivery"] and b["controls"][ch]:
                e["delivery"][ch] = "claimed"
                todo.append((e["id"], ch, e["kind"]))
                if len(todo) >= 5:
                    return todo
    return todo


def run(owner):
    with Session(db) as conn, conn.begin():
        row = locked(conn, owner)
        if not row:
            return
        b = deepcopy(row.state)
        at = m.now()
        sync(conn, b, at)
        checkpoint(b, at)
        if b != row.state:
            save(row, b, at)
    # Optional research and notification failures must not roll back market fills.
    for job in ("strategy", "reports", "outbox"):
        try:
            with Session(db) as conn, conn.begin():
                row = locked(conn, owner)
                b = deepcopy(row.state)
                at = m.now()
                slot = schedule(at)
                if job == "strategy" and b["controls"]["automation"]:
                    auto(conn, b, universe(conn), at)
                elif job == "reports" and slot:
                    if slot == "Market":
                        events(conn, b, at)
                    else:
                        report(conn, b, at, slot)
                elif job == "outbox":
                    todo = relay(b, owner, at)
                if b != row.state:
                    save(row, b, at)
            if job == "outbox":
                for ident, ch, kind in todo:
                    status = "sent"
                    try:
                        deliver(ch, kind)
                    except Exception:  # noqa: BLE001 - isolate tenants and never log provider secrets
                        status = "failed"
                    with Session(db) as conn, conn.begin():
                        row = locked(conn, owner)
                        b = deepcopy(row.state)
                        b["messages"][ident - 1]["delivery"][ch] = status
                        save(row, b, m.now())
        except Exception:  # noqa: BLE001 - isolate tenants and never log provider secrets
            log.error("Paper worker job failed (%s)", job)


if __name__ == "__main__":
    while True:
        try:
            with Session(db) as conn:
                owners = list(conn.scalars(select(m.PaperBook.owner_id)))
            for owner in owners:
                try:
                    run(owner)
                except Exception:  # noqa: BLE001 - isolate tenants and never log provider secrets
                    log.error("Paper synchronization failed")
        except Exception:  # noqa: BLE001 - isolate tenants and never log provider secrets
            log.error("Paper database unavailable")
        time.sleep(30)
