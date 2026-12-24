from copy import deepcopy
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import Field
from sqlalchemy import select

from . import models as m
from .auth import DB, Identity, Input
from .forecast_api import ASSETS
from .paper import (
    Controls,
    Ticket,
    book,
    checkpoint,
    message,
    money,
    reconcile,
    size,
    submit,
    summary,
)
from .paper_market import daily, sector, snapshot, sync, universe

router = APIRouter(prefix="/paper", tags=["Virtual trading"])


class Start(Input):
    capital: float = Field(100000, ge=1, le=1e10)
    source: str = Field("", max_length=128)
    frame: Literal["1d", "1m"] = "1d"


class Connect(Input):
    action: Literal["connect"]
    source: str = Field(min_length=1, max_length=128)


class Order(Ticket):
    action: Literal["order", "size"]


class Cancel(Input):
    action: Literal["cancel", "remove"]
    id: int = Field(gt=0)


class Note(Input):
    action: Literal["journal"]
    text: str = Field(min_length=1, max_length=1000)
    order: int | None = Field(None, gt=0)


class Configure(Input):
    action: Literal["controls"]
    controls: Controls


class Watch(Input):
    action: Literal["watch"]
    asset: int = Field(gt=0)
    kind: Literal["Movement", "Support", "Resistance", "Breakout"]
    level: float = Field(1, gt=0, le=1e9)


class Refresh(Input):
    action: Literal["refresh"]


Command = Annotated[
    Order | Cancel | Note | Configure | Watch | Refresh | Connect,
    Field(discriminator="action"),
]


def locked(conn, owner):
    return conn.scalar(
        select(m.PaperBook).where(m.PaperBook.owner_id == owner).with_for_update()
    )


def save(row, b, at):
    reconcile(b)
    row.state = b
    row.observed_at = row.published_at = row.available_at = row.ingested_at = at


def options(conn):
    return {
        "assets": [
            {"id": k, "symbol": v.symbol, "ai": v.symbol in ASSETS}
            for k, v in universe(conn).items()
        ],
        "sources": [
            {"name": r.name, "mode": r.mode}
            for r in conn.scalars(select(m.Provider).order_by(m.Provider.name))
        ],
    }


def view(row):
    if not row:
        return None
    b = row.state
    return {**b, **summary(b), "updated": row.available_at}


@router.get("")
def read(conn: DB, user: Identity, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    return {
        **options(conn),
        "book": view(
            conn.scalar(select(m.PaperBook).filter_by(owner_id=user.owner_id))
        ),
    }


@router.post("/open", status_code=201)
def create(body: Start, conn: DB, user: Identity, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    conn.scalar(select(m.User).where(m.User.id == user.owner_id).with_for_update())
    if locked(conn, user.owner_id):
        raise HTTPException(409, "Paper account already exists")
    if body.source and not conn.scalar(select(m.Provider).filter_by(name=body.source)):
        raise HTTPException(422, "Import a provider first")
    at = m.now()
    b = book(body.capital, body.source, body.frame, at)
    checkpoint(b, at)
    snapshot(conn, b, at)
    row = m.PaperBook(owner_id=user.owner_id, state=b, **m.local("paper"))
    conn.add(row)
    conn.commit()
    return view(row)


@router.post("/command")
def command(body: Command, conn: DB, user: Identity, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    row = locked(conn, user.owner_id)
    if not row:
        raise HTTPException(404, "Open a virtual account first")
    b = deepcopy(row.state)
    at = m.now()
    assets = universe(conn)
    if isinstance(body, Configure) and body.controls.suspended:
        b["controls"]["suspended"] = True
    sync(conn, b, at)
    at = m.now()
    checkpoint(b, at)
    if isinstance(body, Connect):
        if b["source"]:
            raise HTTPException(409, "Price source already set")
        if not conn.scalar(select(m.Provider).filter_by(name=body.source)):
            raise HTTPException(422, "Unknown source")
        b["source"] = body.source
        snapshot(conn, b, at)
    elif isinstance(body, Order | Watch):
        if not b["source"]:
            raise HTTPException(409, "Connect an NSE data source first")
        a = assets.get(body.asset)
        if not a:
            raise HTTPException(422, "Choose an NSE cash equity")
        if isinstance(body, Watch):
            b["rules"].append(
                dict(
                    **body.model_dump(),
                    id=b.get("last_rule", 0) + 1,
                    symbol=a.symbol,
                    created=at.isoformat(),
                    values=[],
                )
            )
            b["last_rule"] = b["rules"][-1]["id"]
        elif body.action == "size":
            if body.side != "buy":
                raise HTTPException(422, "Sizing is available for entries")
            key = str(a.id)
            histories = {
                k: daily(conn, b["source"], k, at) for k in set(b["positions"]) | {key}
            }
            ref = body.price or next(iter(histories[key].values()), None)
            if not ref:
                raise HTTPException(422, "No reference price")
            price = (
                ref
                if body.price
                else money(ref * (1 + b["controls"]["slip_bp"] / 10000))
            )
            maximum, reason = size(
                b, key, sector(conn, key, at), price, body.stop, histories
            )
            return {"maximum": maximum, "reason": reason, "reference": price}
        else:
            try:
                submit(b, Ticket(**body.model_dump(exclude={"action"})), a.symbol, at)
            except ValueError as exc:
                raise HTTPException(409, str(exc)) from None
    elif isinstance(body, Cancel):
        item = next(
            (
                x
                for x in b["orders" if body.action == "cancel" else "rules"]
                if x["id"] == body.id
            ),
            None,
        )
        if not item:
            raise HTTPException(404, "Unknown item")
        if body.action == "remove":
            b["rules"].remove(item)
        elif item["status"] == "open":
            item.update(status="cancelled", finished=at.isoformat())
        else:
            raise HTTPException(409, "Order is no longer open")
    elif isinstance(body, Note):
        if body.order and body.order > len(b["orders"]):
            raise HTTPException(422, "Unknown order")
        b["journal"].append(
            {"text": body.text, "order": body.order, "at": at.isoformat()}
        )
    elif isinstance(body, Configure):
        ai = body.controls.automation
        if ai and (
            ai not in assets
            or assets[ai].symbol not in ASSETS
            or conn.scalar(select(m.Provider.mode).filter_by(name=b["source"]))
            not in ("eod", "live", "delayed")
        ):
            raise HTTPException(422, "AI requires an eligible stock and non-demo feed")
        for o in b["orders"]:
            if o["status"] == "open" and (
                body.controls.suspended
                or o.get("version")
                and (
                    ai != o["asset"]
                    or body.controls.horizon != b["controls"]["horizon"]
                )
            ):
                o.update(
                    status="cancelled",
                    reason="Controls changed",
                    finished=at.isoformat(),
                )
        if b["controls"]["suspended"] and not body.controls.suspended:
            b["resumed"] = at.isoformat()
        b["controls"] = body.controls.model_dump()
        checkpoint(b, at)
        message(
            b,
            "Controls",
            "Virtual trading paused"
            if body.controls.suspended
            else "Risk settings saved",
            at,
        )
    save(row, b, at)
    conn.commit()
    return view(row)
