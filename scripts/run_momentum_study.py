"""Momentum study on the Nifty 100: signal analysis, then a backtest with costs.

Reads the corrected prices of every company that was a Nifty 100 member
since March 2022 (outputs/prices/NIFTY100_HISTORY/prices.csv), so run
Run_Universe_History_Prices.bat first.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from equity_analytics.research import momentum_report, momentum_study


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
        "--rules", type=Path, default=ROOT / "examples/momentum_study.json"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "outputs/research/momentum"
    )
    args = parser.parse_args(argv)
    try:
        rules = json.loads(args.rules.read_text(encoding="utf-8"))
        result = momentum_study.run(args.prices, args.config, rules)
        report = momentum_report.write(result, args.output)
    except (OSError, KeyError, ValueError) as exc:
        print("Momentum study failed:", exc, file=sys.stderr)
        return 1
    full = result["performance"]["Full period"]
    ic = result["ic_summary"]["Full period"]
    print(f"Mean IC {ic['mean']:.3f} (t = {ic['t_stat']:.2f}, {ic['months']} months)")
    for name, stats in full.items():
        print(f"{name}: {stats['annual_return']:.1%} a year")
    print("Report:", report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
