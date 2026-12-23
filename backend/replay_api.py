from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select, text

from .auth import DB
from .models import ModelVersion as V
from .simulation import Strategy
from .validation import evaluate

router = APIRouter(tags=["Validation"])


@router.get("/replays")
def catalog(conn: DB):
    rows = conn.execute(
        select(V.id, V.published_at, V.version, V.metrics["summary"].label("summary"))
        .where(V.source == "tv12")
        .order_by(V.id.desc())
    )
    return [dict(r._mapping) for r in rows]


@router.post("/replays/{run_id}")
def replay(run_id: int, strategy: Strategy, conn: DB):
    version = conn.scalar(select(V).filter_by(source="tv12", id=run_id))
    if not version:
        raise HTTPException(404, "Unknown replay")
    try:
        return evaluate(version.metrics, strategy)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/issued-forecasts")
def issued(conn: DB, before: int | None = None, limit: int = Query(25, ge=1, le=100)):
    stmt = (
        select(V)
        .where(
            V.source == "tv11",
            V.metrics.op("?")("prediction"),
            V.published_at - V.observed_at <= text("interval '96 hours'"),
        )
        .order_by(V.id.desc())
        .limit(limit)
    )
    if before:
        stmt = stmt.where(V.id < before)
    return [
        {
            "id": v.id,
            "issued": v.published_at,
            "version": v.version,
            "record": v.metrics,
        }
        for v in conn.scalars(stmt)
    ]
