"""Portfolio construction and risk study on the point-in-time Nifty 100.

Needs the historical Nifty 100 prices (run Run_Universe_History_Prices.bat
first). Rules are in examples/portfolio_study.json.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from equity_analytics.research import portfolio_report, portfolio_study


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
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
    parser.add_argument(
        "--rules", type=Path, default=ROOT / "examples/portfolio_study.json"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "outputs/research/portfolio"
    )
    args = parser.parse_args(argv)
    try:
        rules = json.loads(args.rules.read_text(encoding="utf-8"))
        result = portfolio_study.run(args.prices, args.config, rules)
        report = portfolio_report.write(result, args.output)
    except (OSError, KeyError, ValueError) as exc:
        print("Portfolio study failed:", exc, file=sys.stderr)
        return 1
    for name, s in result["stats"].items():
        print(
            f"{name}: {s['annual_return']:.1%} a year, "
            f"volatility {s['annual_volatility']:.1%}"
        )
    print("Report:", report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
