"""Point-in-time index membership rebuilt from a dated list of changes.

NSE publishes each review as exclusions and inclusions with an effective
date. Starting from a stored constituent list (the anchor), earlier lists are
rebuilt by undoing the changes in reverse order. Every step is checked: an
included company must be in the later list and an excluded one must not, so a
mistyped symbol or a missing change stops the rebuild instead of producing a
wrong list.
"""

import json
from datetime import date
from pathlib import Path


def _date(value, name):
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be an ISO date (YYYY-MM-DD)") from None


def load_changes(path):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("schema_version") != 1:
        raise ValueError("Unsupported index-changes schema")
    anchor = _date(payload["anchor"]["effective_on"], "anchor.effective_on")
    reliable = _date(payload["reliable_from"], "reliable_from")
    aliases = payload.get("aliases", {})
    changes, seen = [], set()
    for c in payload["changes"]:
        effective = _date(c["effective_on"], "effective_on")
        if effective in seen:
            raise ValueError(f"Two change records share {effective}")
        if not effective <= anchor:
            raise ValueError(f"Change {effective} is after the anchor list")
        if not c.get("source", {}).get("url", "").startswith("https://"):
            raise ValueError(f"Change {effective} needs a source URL")
        seen.add(effective)
        changes.append(
            {
                **c,
                "effective_on": effective,
                "excluded": [aliases.get(s, s) for s in c["excluded"]],
                "included": [aliases.get(s, s) for s in c["included"]],
            }
        )
    if not reliable <= min(seen):
        raise ValueError("reliable_from cannot be after the earliest change")
    changes.sort(key=lambda c: c["effective_on"], reverse=True)
    return {
        **payload,
        "anchor_date": anchor,
        "reliable_from": reliable,
        "aliases": aliases,
        "changes": changes,
    }


def rebuild(anchor_members, history):
    """Every list from the anchor back to ``reliable_from``.

    Returns [(effective_on, frozenset of members)], latest first. The first
    entry is the anchor; each later entry is the list that applied before the
    previous entry's change.
    """
    current = set(anchor_members)
    if not current:
        raise ValueError("The anchor list is empty")
    lists = [(history["anchor_date"], frozenset(current))]
    for c in history["changes"]:
        missing = [s for s in c["included"] if s not in current]
        present = [s for s in c["excluded"] if s in current]
        if missing or present:
            raise ValueError(
                f"Change effective {c['effective_on']} does not fit the later list: "
                f"included but absent {missing}, excluded but present {present}"
            )
        current = (current - set(c["included"])) | set(c["excluded"])
        lists.append((c["effective_on"], frozenset(current)))
    # lists[k] applies from changes[k-1]'s date back to changes[k]'s date.
    starts = [c["effective_on"] for c in history["changes"]]
    periods = []
    for k, (_, members) in enumerate(lists):
        start = starts[k] if k < len(starts) else None
        periods.append((start, members))
    return periods


def members_on(day, periods, history):
    """The list in force on ``day`` (ISO date or date)."""
    day = _date(str(day)[:10], "day")
    if day < history["reliable_from"]:
        raise ValueError(
            f"Membership before {history['reliable_from']} is not reconstructed"
        )
    for start, members in periods:
        if start is None or day >= start:
            return members
    raise ValueError(f"No list covers {day}")


def all_members(periods, history):
    """Every company that was a member at some point in the covered period.

    The oldest list applies before the earliest change; it counts only if
    ``reliable_from`` is earlier than that change.
    """
    out = set()
    earliest = periods[-2][0] if len(periods) > 1 else None
    for start, members in periods:
        if start is None and earliest and history["reliable_from"] >= earliest:
            continue
        out |= members
    return out


def membership_matrix(dates, periods, history, columns):
    """Boolean table: True where a column was a member on that date."""
    import pandas as pd

    rows = {}
    for d in dates:
        members = members_on(pd.Timestamp(d).date().isoformat(), periods, history)
        rows[d] = [c in members for c in columns]
    return pd.DataFrame.from_dict(rows, orient="index", columns=list(columns))
