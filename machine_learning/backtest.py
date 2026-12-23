"""Reconstruct forecasts from historical vintages without changing issued records."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.forecast_api import ASSETS, HORIZONS
from backend.global_data import IST
from backend.market import holidays
from backend.models import ModelVersion
from backend.simulation import SessionBar
from backend.storage import db
from backend.validation import gates

from .engine import Insufficient, run
from .evidence import profile
from .features import context, dataset, prices


def regimes(row):
    move = row["return_20"]
    tags = ["Bull" if move >= 5 else "Bear" if move <= -5 else "Sideways"]
    if row.daily <= -5 or move <= -15:
        tags.append("Crash")
    if row.sigma >= 2:
        tags.append("High volatility")
    if (row.get("geo_risk") or 0) >= 50:
        tags.append("Geopolitical crisis")
    if any(
        pd.notna(row.get(k)) and row[k] != 0
        for k in ("change_REPO", "change_FEDHIGH", "change_FEDLOW")
    ):
        tags.append("Rate change")
    if row.get("elections", 0) > 0:
        tags.append("Election")
    if any(
        pd.notna(row.get(k)) and row[k] >= 5 for k in ("level_ININF", "level_USINF")
    ):
        tags.append("Inflation")
    return tags


def reconstruct(frame, fields, h, window, day):
    labelled = frame[frame.end.notna()]
    n = len(labelled)
    cuts = [int(n * f) for f in (0.55, 0.65, 0.75, 0.85)]
    if cuts[0] < 600 + h:
        raise Insufficient(
            "Insufficient history for three folds and a separate holdout"
        )
    output = []
    audits = []
    for i, start in enumerate(cuts):
        boundary = labelled.index[start]
        final = i == 3
        stop = labelled.index[cuts[i + 1]] if not final else None
        # Select by known label end before slicing a rolling window.
        earlier = labelled[labelled.end < boundary]
        left = (
            earlier.index[-window]
            if window and len(earlier) >= window
            else frame.index[0]
        )
        training = frame.loc[left:]
        if not final:
            training = training[training.index < stop].copy()
        # Keep the unlabelled tail for GARCH but remove cross-boundary outcomes.
        training = training.copy()
        if stop is not None:
            training.loc[training.end >= stop, "end"] = pd.NaT
        fold = run(training, fields, h, replay_start=boundary)
        records = fold.pop("rows")
        if not final:
            fold.pop("origin")
        for r in records:
            t = pd.Timestamp(r["at"])
            r.update(
                day=day(t),
                end_day=day(pd.Timestamp(r["end"])),
                period="holdout" if final else "development",
                fold=i,
                regimes=regimes(frame.loc[t]),
            )
            output.append(r)
        audits.append(
            {
                **fold,
                "from": records[0]["day"],
                "to": records[-1]["day"],
                "n": len(records),
                "start": left.isoformat(),
            }
        )
    return output, audits


def load_tape(path, rows, metal):
    if not path:
        return []
    zone = UTC if metal else IST
    bars = [
        SessionBar.model_validate_json(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]
    subset = [b for b in bars if rows[0]["day"] < str(b.day) <= rows[-1]["end_day"]]
    expected = pd.bdate_range(
        rows[0]["day"],
        rows[-1]["end_day"],
        freq="C",
        holidays=list(holidays("METALS" if metal else "NSE")),
    ).date[1:]
    if list(expected) != [b.day for b in subset]:
        raise ValueError("Execution tape must cover every session in order")
    for b in subset:
        if (
            b.open_at.astimezone(zone).date() != b.day
            or b.close_at.astimezone(zone).date() != b.day
        ):
            raise ValueError("Session day mismatch")
    return [b.model_dump(mode="json") for b in subset]


def build(conn, asset, h, window, source=None, tape=None):
    at = datetime.now(UTC)
    raw, provider, filings = prices(conn, asset, at, source)
    refs = {}
    frame, fields = dataset(
        raw, h, lambda ts: context(conn, at, asset, ts, filings, refs)
    )
    metal = asset in ("GOLD", "SILVER")
    zone = UTC if metal else IST
    days = {
        t: str(o.astimezone(zone).date())
        for t, o in zip(raw.index, raw.observed)
        if pd.notna(t)
    }
    rows, folds = reconstruct(frame, fields, h, window, days.__getitem__)
    bars = load_tape(tape, rows, metal)
    data = {
        "rows": rows,
        "folds": folds,
        "horizon": h,
        "bars": bars,
        "feature_digest": hashlib.sha256(frame.to_csv().encode()).hexdigest(),
    }
    data["summary"] = {
        "asset": asset,
        "source": provider,
        "horizon": h,
        "window": window,
        "from": rows[0]["day"],
        "to": rows[-1]["end_day"],
        "holdout": folds[-1]["from"],
        "instrument": bars[0]["instrument"] if bars else None,
        **gates(data),
    }
    current = folds[-1].pop("origin")
    data["evidence"] = {
        "observed": raw.observed.iloc[-1].isoformat(),
        "regimes": regimes(frame.iloc[-1]),
        "agents": profile(frame, rows, refs, provider, raw.observed.iloc[-1]),
        "price": current["price"],
        "forecast": current if data["summary"]["status"] == "Validated" else None,
    }
    version = hashlib.sha256(
        json.dumps(data, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()[:24]
    now = datetime.now(UTC)
    conn.execute(
        insert(ModelVersion)
        .values(
            source="tv12",
            name=f"replay/{asset}/{h}",
            version=version,
            observed_at=datetime.fromisoformat(rows[-1]["end"]),
            published_at=now,
            available_at=now,
            trained_until=datetime.fromisoformat(folds[-1]["calibration_end"]),
            metrics=data,
        )
        .on_conflict_do_nothing(index_elements=["name", "version"])
    )
    return version, data["summary"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset", choices=ASSETS, required=True)
    parser.add_argument("--horizon", type=int, choices=HORIZONS, required=True)
    parser.add_argument("--source")
    parser.add_argument("--tape", type=Path)
    parser.add_argument(
        "--window",
        type=int,
        default=0,
        help="0 expands, otherwise keep this many mature origins",
    )
    args = parser.parse_args()
    if args.window and args.window < 600:
        parser.error("Rolling window requires at least 600 origins")
    try:
        with Session(db) as conn, conn.begin():
            print(
                build(
                    conn, args.asset, args.horizon, args.window, args.source, args.tape
                )
            )
    except (Insufficient, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
