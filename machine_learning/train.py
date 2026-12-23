"""Offline worker. Commit one immutable, reproducible experiment per input snapshot."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.forecast_api import ASSETS, HORIZONS, key
from backend.models import ModelVersion
from backend.storage import db

from .engine import Insufficient, run
from .features import context, dataset, prices


def experiment(conn, asset, h, source=None):
    at = datetime.now(UTC)
    name = key(asset, h)
    meta = {
        "asset": asset,
        "horizon": h,
        "unit": "USD/troy oz"
        if asset in ("GOLD", "SILVER")
        else "points"
        if "NIFTY" in asset
        else "INR",
        "experimental": True,
        "source": source,
        "packages": {
            p: version(p)
            for p in (
                "pandas",
                "numpy",
                "scikit-learn",
                "catboost",
                "lightgbm",
                "arch",
                "shap",
            )
        },
    }
    import xgboost

    meta["packages"]["xgboost"] = xgboost.__version__
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")):
        digest.update(path.read_bytes())
    observed = at
    try:
        raw, provider, filings = prices(conn, asset, at, source)
        observed = raw.observed.iloc[-1].to_pydatetime()
        meta.update(
            source=provider,
            close_at=observed.isoformat(),
            sessions=int(raw.price.count()),
        )
        frame, fields = dataset(
            raw, h, lambda ts: context(conn, at, asset, ts, filings)
        )
        digest.update(frame.to_csv(float_format="%.17g").encode())
        meta["coverage_by_feature"] = {k: int(frame[k].count()) for k in fields}
        digest.update(json.dumps(meta, sort_keys=True).encode())
        code = digest.hexdigest()[:20]
        previous = conn.scalar(select(ModelVersion).filter_by(name=name, version=code))
        if previous:
            return previous.metrics
        meta.update(run(frame, fields, h))
    except Insufficient as exc:
        meta["validation"] = str(exc)
        digest.update(json.dumps(meta, sort_keys=True).encode())
        code = digest.hexdigest()[:20]
    now = datetime.now(UTC)
    json.dumps(meta, allow_nan=False)
    conn.execute(
        insert(ModelVersion)
        .values(
            name=name,
            version=code,
            source="tv11",
            observed_at=observed,
            published_at=now,
            available_at=now,
            trained_until=datetime.fromisoformat(meta["calibration_end"])
            if "calibration_end" in meta
            else observed,
            metrics=meta,
        )
        .on_conflict_do_nothing(index_elements=["name", "version"])
    )
    return meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset", choices=ASSETS, required=True)
    parser.add_argument("--horizon", type=int, choices=HORIZONS)
    parser.add_argument("--source")
    args = parser.parse_args()
    for h in [args.horizon] if args.horizon else HORIZONS:
        with Session(db) as conn, conn.begin():
            report = experiment(conn, args.asset, h, args.source)
            print(
                args.asset, h, report["validation"], report.get("rmse", {}), flush=True
            )


if __name__ == "__main__":
    main()
