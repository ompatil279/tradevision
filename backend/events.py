"""Best-effort per-account change notifications. Re-read REST on reconnect."""

import asyncio
import logging
import os

import redis.asyncio as aio
from fastapi import HTTPException, WebSocket, WebSocketDisconnect
from redis import RedisError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from .auth import resolve
from .storage import cache, db


def notify(owner: int, entity: str):
    try:
        cache.publish(f"tv:updates:{owner}", entity)
    except RedisError:
        logging.getLogger("uvicorn.error").warning("Change notification unavailable")


def verify(token):
    with Session(db) as conn:
        return resolve(conn, token).owner_id


async def changes(ws: WebSocket):
    await ws.accept()
    try:
        token = await asyncio.wait_for(ws.receive_text(), timeout=5)
        owner = await run_in_threadpool(verify, token)
        async with (
            aio.Redis.from_url(
                os.environ["REDIS_URL"], decode_responses=True
            ) as client,
            client.pubsub() as stream,
        ):
            await stream.subscribe(f"tv:updates:{owner}")
            await ws.send_json({"type": "ready"})
            while True:
                message = await stream.get_message(
                    ignore_subscribe_messages=True, timeout=10
                )
                await run_in_threadpool(verify, token)
                await ws.send_json(
                    {"type": "changed", "resource": message["data"]}
                    if message
                    else {"type": "heartbeat"}
                )
    except (HTTPException, TimeoutError):
        await ws.close(code=1008)
    except (WebSocketDisconnect, OSError):
        return
    except RedisError:
        await ws.close(code=1013)
