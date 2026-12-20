"""Saved fundamentals downloads.

Every download is written once, named by the SHA-256 of its bytes, and never
changed. Reading picks, for each company, the latest download retrieved at
or before an optional cut-off, so an earlier view of the data can always be
reproduced.
"""

import hashlib
import json
from pathlib import Path

import pandas as pd

from ..market.store import utc_timestamp
from .yahoo import validate_snapshot

COLUMNS = ("instrument_id", "frequency", "period_end", "field", "value", "retrieved_at")


def snapshot_bytes(snapshot):
    validate_snapshot(snapshot)
    return json.dumps(snapshot, indent=2, allow_nan=False).encode("utf-8")


def save(snapshot, folder):
    """Write a snapshot unless an identical one exists; return its path."""
    raw = snapshot_bytes(snapshot)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (hashlib.sha256(raw).hexdigest() + ".json")
    if not path.exists():
        path.write_bytes(raw)
    return path


def load(folder, known_at=None):
    """Latest valid snapshot per company, optionally as of a retrieval time."""
    cutoff = utc_timestamp(known_at) if known_at else None
    latest = {}
    for path in sorted(Path(folder).glob("*.json")):
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != path.stem:
            raise ValueError(f"{path.name} was changed after it was saved")
        snapshot = validate_snapshot(json.loads(raw))
        stamp = utc_timestamp(snapshot["source"]["retrieved_at"])
        if cutoff and stamp > cutoff:
            continue
        key = snapshot["instrument"]["instrument_id"]
        if key not in latest or (stamp, path.stem) > latest[key][0]:
            latest[key] = ((stamp, path.stem), snapshot)
    return {key: snapshot for key, (_, snapshot) in sorted(latest.items())}


def long_table(snapshots):
    """One row per company, period and item."""
    rows = [
        (
            s["instrument"]["instrument_id"],
            p["frequency"],
            p["period_end"],
            field,
            value,
            s["source"]["retrieved_at"],
        )
        for s in snapshots.values()
        for p in s["periods"]
        for field, value in p["values"].items()
    ]
    return pd.DataFrame(rows, columns=COLUMNS)


def read_table(path):
    """Read ``fundamentals.csv`` written by the fundamentals pipeline."""
    table = pd.read_csv(path, encoding="utf-8-sig", parse_dates=["period_end"])
    missing = set(COLUMNS) - set(table.columns)
    if missing:
        raise ValueError(f"fundamentals.csv lacks {sorted(missing)}")
    return table
