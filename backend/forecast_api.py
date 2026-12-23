"""Read-only access to experiments. No fitting in HTTP requests."""

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from .auth import DB
from .models import ModelVersion

router = APIRouter(tags=["Experimental forecasts"])
ASSETS = (
    "NIFTY 50",
    "BANK NIFTY",
    "GOLD",
    "SILVER",
    "RELIANCE",
    "TCS",
    "HDFCBANK",
    "INFY",
    "ICICIBANK",
)
HORIZONS = (1, 3, 5, 21)


def key(asset, horizon):
    return f"tv11/{asset}/{horizon}"


@router.get("/forecasts")
def forecasts(
    conn: DB,
    asset: str = "NIFTY 50",
    horizon: int = 1,
    limit: int = Query(5, ge=1, le=25),
):
    if asset not in ASSETS or horizon not in HORIZONS:
        raise HTTPException(422, "Unsupported asset or horizon")
    now = datetime.now(UTC)
    versions = conn.scalars(
        select(ModelVersion)
        .where(
            ModelVersion.name == key(asset, horizon),
            ModelVersion.source == "tv11",
            ModelVersion.available_at <= now,
        )
        .order_by(ModelVersion.available_at.desc(), ModelVersion.id.desc())
        .limit(limit)
    )
    results = []
    for row in versions:
        stale = now - row.observed_at > timedelta(hours=96)
        info = {
            **row.metrics,
            "model_version": row.version,
            "prediction_timestamp": row.published_at,
            "experimental": True,
            "stale": stale,
            "data_age_hours": round((now - row.observed_at).total_seconds() / 3600, 2),
        }
        if stale and info.pop("prediction", None):
            info["validation"] = "Withheld · stale close"
        results.append(info)
    return {
        "assets": ASSETS,
        "horizons": HORIZONS,
        "asset": asset,
        "horizon": horizon,
        "experimental": True,
        "runs": results,
    }
