"""Rebuild historical Nifty 100 lists and write a price config covering them.

Reads the stored-list price config written by run_universe.py (the anchor)
and examples/nifty100_changes.json, checks every change against the lists,
and writes a config with every company that was a member since the changes
file's reliable_from date, so their prices can be downloaded.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from equity_analytics.universe.history import all_members, load_changes, rebuild


def history_config(anchor_config, history):
    universe = anchor_config.get("universe", {})
    if universe.get("effective_on") != history["anchor_date"]:
        raise ValueError(
            "The stored list is effective "
            f"{universe.get('effective_on')}, but the changes file is anchored "
            f"on {history['anchor_date']}. Add the changes since then to "
            "examples/nifty100_changes.json and move its anchor."
        )
    equities = [i for i in anchor_config["instruments"] if i["kind"] == "equity"]
    others = [i for i in anchor_config["instruments"] if i["kind"] != "equity"]
    periods = rebuild([i["instrument_id"] for i in equities], history)
    known = {i["instrument_id"] for i in equities}
    former = sorted(all_members(periods, history) - known)
    instruments = equities + [
        {
            "instrument_id": symbol,
            "ticker": symbol + ".NS",
            "name": symbol,
            "currency": "INR",
            "kind": "equity",
        }
        for symbol in former
    ]
    return {
        **anchor_config,
        "instruments": instruments + others,
        "universe": {
            **universe,
            "survivorship_biased": False,
            "point_in_time_from": history["reliable_from"],
            "former_members": former,
            "note": (
                "Members on each date come from the dated changes in "
                "examples/nifty100_changes.json, so former members are included "
                f"from {history['reliable_from']}."
            ),
        },
    }, periods


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    folder = ROOT / "outputs/universe/NIFTY100"
    parser.add_argument("--config", type=Path, default=folder / "market_config.json")
    parser.add_argument(
        "--changes", type=Path, default=ROOT / "examples/nifty100_changes.json"
    )
    parser.add_argument(
        "--output", type=Path, default=folder / "market_config_history.json"
    )
    args = parser.parse_args(argv)
    try:
        anchor = json.loads(args.config.read_text(encoding="utf-8"))
        history = load_changes(args.changes)
        config, periods = history_config(anchor, history)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(config, indent=2), encoding="utf-8")
    except (OSError, KeyError, ValueError) as exc:
        print("Universe history failed:", exc, file=sys.stderr)
        return 1
    for start, members in periods:
        label = start or f"before {periods[-2][0]}"
        print(f"List from {label}: {len(members)} members")
    print(f"{len(config['universe']['former_members'])} former members added")
    print("Config:", args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
