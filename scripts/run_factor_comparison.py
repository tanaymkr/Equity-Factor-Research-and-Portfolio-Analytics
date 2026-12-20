"""Compare every factor over the same months on total returns.

Runs each study from its rules file (all on total returns), cuts the results
to the holding months every factor covers, and reports signal strength,
portfolio returns, correlations between factors and data checks. Needs the
historical prices and the financial statements (Run_Fundamentals.bat).
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from equity_analytics.research import factor_comparison, factor_comparison_report

RULES = [
    "examples/value_study.json",
    "examples/quality_study.json",
    "examples/momentum_study.json",
    "examples/low_volatility_study.json",
    "examples/size_study.json",
    "examples/growth_study.json",
    "examples/dividend_yield_study.json",
    "examples/multi_factor_study.json",
]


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
    parser.add_argument("--fundamentals", type=Path, default=None)
    parser.add_argument("--rules", type=Path, nargs="+", default=None)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "outputs/research/factor_comparison"
    )
    args = parser.parse_args(argv)
    try:
        rules = args.rules or [Path(p) for p in RULES]
        result = factor_comparison.run(
            args.prices, args.config, rules, statements=args.fundamentals
        )
        report = factor_comparison_report.write(result, args.output)
    except (OSError, KeyError, ValueError) as exc:
        print("Factor comparison failed:", exc, file=sys.stderr)
        return 1
    print(f"Holding months {result['window'][0]} to {result['window'][1]}")
    for name, row in result["rows"].items():
        print(
            f"{name}: IC {row['ic']['mean']:.3f} (t = {row['ic']['t_stat']:.2f}); "
            f"top fifth {row['portfolio']['annual_return']:.1%} a year, "
            f"{row['portfolio']['active_return']:+.1%} against its universe"
        )
    print("Report:", report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
