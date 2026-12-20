"""Calculate a rules-based factor index on the point-in-time Nifty 100.

Methodologies are in examples/indices/. Needs the historical Nifty 100 prices
(run Run_Universe_History_Prices.bat first).
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from equity_analytics.research import factor_index, index_report

DEFAULTS = [
    ROOT / "examples/indices/nifty100_momentum_20.json",
    ROOT / "examples/indices/nifty100_low_volatility_20.json",
]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("methodology", type=Path, nargs="*", default=DEFAULTS)
    parser.add_argument(
        "--prices",
        type=Path,
        default=ROOT / "outputs/prices/NIFTY100_HISTORY/prices.csv",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=ROOT / "outputs/universe/NIFTY100/market_config_history.json",
    )
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/indices")
    args = parser.parse_args(argv)
    try:
        for path in args.methodology:
            m = factor_index.load_methodology(path)
            result = factor_index.build(args.prices, args.config, m)
            report = index_report.write(result, args.output / path.stem)
            s = result["stats"]["Index"]
            print(
                f"{m['name']}: {s['annual_return']:.1%} a year, "
                f"volatility {s['annual_volatility']:.1%}, "
                f"{len(result['reviews'])} reviews"
            )
            print("Report:", report)
    except (OSError, KeyError, ValueError) as exc:
        print("Index calculation failed:", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
