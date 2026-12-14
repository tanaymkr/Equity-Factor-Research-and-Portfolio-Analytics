"""Sourced price corrections for corporate actions the vendor did not adjust.

Each correction multiplies every price before ``apply_before`` by a factor, so
the history is comparable with prices after the event. Stored snapshots are
never changed: corrections are applied to a copy when a snapshot is read.

A correction is applied only where the vendor series shows the step it is
meant to remove. Before applying it, the ratio of the first price on or after
``apply_before`` to the last price before it is compared with the factor:

- ratio close to the factor: the step is there; the correction is applied;
- ratio close to 1: the vendor has already adjusted; nothing is applied;
- anything else: the correction is rejected, because applying it could
  create an error rather than remove one.

Factor rules:

- demerger: price discovered in NSE's special pre-open session on the ex-date
  divided by the previous close. NSE uses this price to separate the parent
  from the demerged businesses, so the factor removes exactly the value that
  left and no market movement.
- bonus: shares held / (shares held + bonus shares).
- demerger_overadjusted: the vendor adjusted for a demerger, but by too much,
  leaving a false rise on the ex-date. The factor (above 1) moves the earlier
  prices to where the demerger rule above would put them:
  pre-open price x later adjustments / vendor's previous close, where later
  adjustments is the product of the vendor's bonus or split factors after
  the event (its prices are on today's share basis).
"""

import copy
import json
import math
from pathlib import Path

from .store import iso_date

EVENTS = {"demerger", "bonus", "demerger_overadjusted"}
FIELDS = ("close", "adjusted_close")


def _positive(value, name):
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive finite number")
    return float(value)


def correction_factor(correction):
    event, inputs = correction["event"], correction["inputs"]
    if event == "demerger":
        before = _positive(inputs["previous_close"], "previous_close")
        spos = _positive(inputs["spos_price"], "spos_price")
        if spos >= before:
            raise ValueError("A demerger must lower the parent's price")
        return spos / before
    if event == "bonus":
        held = _positive(inputs["shares_held"], "shares_held")
        new = _positive(inputs["bonus_shares"], "bonus_shares")
        return held / (held + new)
    if event == "demerger_overadjusted":
        before = _positive(inputs["previous_close"], "previous_close")
        spos = _positive(inputs["spos_price"], "spos_price")
        later = _positive(inputs["later_adjustment"], "later_adjustment")
        vendor = _positive(inputs["vendor_previous_close"], "vendor_previous_close")
        if spos >= before or later > 1:
            raise ValueError("Invalid demerger or later-adjustment inputs")
        factor = spos * later / vendor
        if factor <= 1:
            raise ValueError("An over-adjusted demerger must raise earlier prices")
        return factor
    raise ValueError(f"Unsupported correction event: {event}")


def validate_corrections(payload):
    if payload.get("schema_version") != 1:
        raise ValueError("Unsupported price-correction schema")
    tolerance = _positive(payload["tolerance"], "tolerance")
    if tolerance >= 0.5:
        raise ValueError("Tolerance must be below 0.5")
    seen = set()
    rows = []
    for c in payload["corrections"]:
        for key in ("instrument_id", "event", "ex_date", "apply_before", "inputs"):
            if key not in c:
                raise ValueError(f"Correction is missing {key}")
        if c["event"] not in EVENTS:
            raise ValueError(f"Unsupported correction event: {c['event']}")
        iso_date(c["ex_date"])
        iso_date(c["apply_before"])
        if not c.get("sources"):
            raise ValueError(f"{c['instrument_id']}: every correction needs a source")
        for s in c["sources"]:
            if not s.get("title") or not str(s.get("url", "")).startswith("https://"):
                raise ValueError(f"{c['instrument_id']}: source needs a title and URL")
        key = (c["instrument_id"], c["apply_before"])
        if key in seen:
            raise ValueError(f"Duplicate correction {key}")
        seen.add(key)
        factor = correction_factor(c)
        # A factor near 1 could not be told apart from an adjusted series.
        if abs(factor - 1) <= 2 * tolerance:
            raise ValueError(
                f"{c['instrument_id']}: factor {factor:.4f} is too close to 1 "
                "to verify against the vendor series"
            )
        rows.append({**c, "factor": factor})
    return {"tolerance": tolerance, "corrections": rows}


def load_corrections(path):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return validate_corrections(payload)


def _step(bars, field, boundary):
    before = [b for b in bars if b["date"] < boundary and b.get(field) is not None]
    after = [b for b in bars if b["date"] >= boundary and b.get(field) is not None]
    if not before or not after:
        return None
    return before[-1], after[0]


def apply_corrections(snapshot, corrections):
    """Return a corrected copy of one snapshot and a record of what was done."""
    out = copy.deepcopy(snapshot)
    instrument_id = out["instrument"]["instrument_id"]
    tolerance = corrections["tolerance"]
    records = []
    for c in corrections["corrections"]:
        if c["instrument_id"] != instrument_id:
            continue
        if out["instrument"]["kind"] != "equity":
            raise ValueError(f"{instrument_id}: corrections apply to equities only")
        boundary, factor = c["apply_before"], c["factor"]
        for field in FIELDS:
            record = {
                "instrument_id": instrument_id,
                "event": c["event"],
                "ex_date": c["ex_date"],
                "apply_before": boundary,
                "field": field,
                "factor": factor,
            }
            step = _step(out["bars"], field, boundary)
            if step is None:
                records.append({**record, "status": "outside series"})
                continue
            prior, first = step
            ratio = first[field] / prior[field]
            record.update(
                vendor_from=prior["date"],
                vendor_to=first["date"],
                vendor_ratio=ratio,
                return_after_correction=ratio / factor - 1,
            )
            if abs(ratio / factor - 1) <= tolerance:
                for b in out["bars"]:
                    if b["date"] < boundary and b.get(field) is not None:
                        b[field] *= factor
                records.append({**record, "status": "applied"})
            elif abs(ratio - 1) <= tolerance:
                records.append(
                    {**record, "status": "already adjusted by vendor; not applied"}
                )
            else:
                raise ValueError(
                    f"{instrument_id} {field}: vendor ratio {ratio:.4f} around "
                    f"{boundary} matches neither the factor {factor:.4f} nor an "
                    "adjusted series; check the correction date and inputs"
                )
    out["price_corrections"] = records
    return out, records
