"""Download annual financial statements for every company in a price config.

Each download is saved unchanged under <output>/downloads, named by its
SHA-256, and never overwritten, so earlier downloads stay available. Without
--download, the saved downloads are read again and the outputs rebuilt.
"""

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from equity_analytics.fundamentals import report, store, yahoo
from equity_analytics.fundamentals.audit import audit


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=ROOT / "outputs/universe/NIFTY100/market_config_history.json",
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "outputs/fundamentals/NIFTY100_HISTORY"
    )
    parser.add_argument("--download", action="store_true")
    parser.add_argument(
        "--start", default="2015-01-01", help="Earliest fiscal year end to request"
    )
    parser.add_argument(
        "--pause", type=float, default=0.5, help="Seconds between requests"
    )
    parser.add_argument(
        "--known-at",
        help="Use the latest download retrieved at or before this time "
        "(ISO, with timezone). Default: the latest download.",
    )
    args = parser.parse_args(argv)
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        equities = [i for i in config["instruments"] if i["kind"] == "equity"]
        if not equities:
            raise ValueError("The config has no equities")
        folder = args.output / "downloads"
        unavailable = []
        if args.download:
            end = datetime.now(UTC).date().isoformat()
            for n, instrument in enumerate(equities, start=1):
                print(f"[{n}/{len(equities)}] {instrument['ticker']}", flush=True)
                try:
                    snapshot = yahoo.download(instrument, args.start, end)
                    store.save(snapshot, folder)
                except (OSError, ValueError) as exc:
                    print("  unavailable:", exc, flush=True)
                    unavailable.append(
                        {
                            "instrument_id": instrument["instrument_id"],
                            "error": str(exc),
                        }
                    )
                time.sleep(args.pause)
        snapshots = store.load(folder, known_at=args.known_at)
        configured = {i["instrument_id"]: i for i in equities}
        snapshots = {k: v for k, v in snapshots.items() if k in configured}
        for key, snapshot in snapshots.items():
            if snapshot["instrument"] != {
                k: configured[key][k] for k in yahoo.INSTRUMENT_KEYS
            }:
                raise ValueError(f"{key}: saved download differs from the config")
        if not snapshots:
            raise ValueError("No saved downloads; run with --download")
        if not args.download:
            previous = args.output / "unavailable.json"
            if previous.exists():
                unavailable = json.loads(previous.read_text(encoding="utf-8"))
        table = store.long_table(snapshots)
        stamps = sorted(s["source"]["retrieved_at"] for s in snapshots.values())
        result = {
            "universe": config.get("universe", {}).get("universe_id", "universe"),
            "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "source": {
                "provider": yahoo.PROVIDER,
                "first_retrieved": stamps[0],
                "last_retrieved": stamps[-1],
                "known_at": args.known_at,
            },
            "companies_with_statements": len(snapshots),
            "audit": audit(table, list(configured), unavailable),
        }
        path = report.write(result, table, args.output)
    except (OSError, KeyError, ValueError, TypeError) as exc:
        print("Fundamentals pipeline failed:", exc, file=sys.stderr)
        return 1
    cov = result["audit"]["coverage"]["by_year"]
    print(f"Statements for {len(snapshots)} of {len(configured)} companies")
    for row in cov:
        print(f"  fiscal years ending {row['year']}: {row['companies']} companies")
    print("Report:", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
