"""The momentum study: signal analysis first, then a backtest with costs."""

from itertools import pairwise

import pandas as pd

from . import analysis, backtest, panel, signals


def _periods(index, test_from):
    test_from = pd.Timestamp(test_from)
    first, last = index.min(), index.max()
    return [
        ("Full period", first, last),
        ("In-sample", first, test_from - pd.Timedelta(days=1)),
        ("Test (held back)", test_from, last),
    ]


def run(prices_csv, config_json, rules):
    daily, benchmark, config = panel.load_prices(prices_csv, config_json)
    rebalance = panel.month_ends(benchmark)
    monthly = panel.prices_at(daily, rebalance)
    s, a = rules["signal"], rules["analysis"]
    lo, hi = s["winsorise"]
    raw = signals.momentum(monthly, s["lookback_months"], s["skip_months"])
    scores = signals.zscore(signals.winsorise(raw, lo, hi))
    scores = scores.loc[signals.valid_rows(scores, a["minimum_names"])]
    next_month = signals.forward_returns(monthly).loc[scores.index]

    # Signal analysis: IC is dated by the END of the month it predicts, so it
    # lines up with the backtest's holding months.
    ic = analysis.information_coefficient(scores, next_month, a["minimum_names"])
    ends = dict(pairwise(rebalance))
    ic.index = [ends[d] for d in ic.index]
    quintiles = analysis.quantile_returns(
        scores, next_month, a["quantiles"], a["minimum_names"]
    )
    quintiles.index = [ends[d] for d in quintiles.index]
    top, bottom = quintiles.columns[-1], quintiles.columns[0]
    spread = (quintiles[top] - quintiles[bottom]).rename("spread")
    periods = _periods(ic.index, rules["test_period_from"])
    decay = analysis.ic_decay(scores, monthly, a["decay_horizons"], a["minimum_names"])

    robustness = {}
    for lookback in a.get("robustness_lookbacks", []):
        alt = signals.zscore(
            signals.winsorise(
                signals.momentum(monthly, lookback, s["skip_months"]), lo, hi
            )
        ).reindex(scores.index)
        robustness[lookback] = analysis.summarise(
            analysis.information_coefficient(alt, next_month, a["minimum_names"])
        )

    # Backtest.
    p, c = rules["portfolio"], rules["costs"]
    if p["weighting"] != "equal":
        raise ValueError("Only equal weighting is implemented")
    trades = backtest.run(
        scores, daily, list(scores.index), p["top_fraction"], c["bps_per_side"]
    )
    universe = backtest.equal_weight_universe(scores, monthly, list(scores.index))
    index = backtest.index_returns(benchmark, rebalance).reindex(trades.index)
    rf = rules["risk_free_rate"]
    series = {
        "Momentum (after costs)": trades["net_return"],
        "Momentum (before costs)": trades["gross_return"],
        "Equal-weight universe": universe.reindex(trades.index),
        f"{config['benchmark_id']} index": index,
    }
    performance = {
        label: {
            name: backtest.performance(
                r.loc[first:last],
                rf,
                None if name.endswith("index") else index.loc[first:last],
            )
            for name, r in series.items()
        }
        for label, first, last in _periods(trades.index, rules["test_period_from"])
    }
    sensitivity = {}
    for bps in c["sensitivity_bps_per_side"]:
        net = (1 - trades["turnover_one_way"] * 2 * bps / 10_000) * (
            1 + trades["gross_return"]
        ) - 1
        sensitivity[bps] = backtest.performance(net, rf, index)

    return {
        "rules": rules,
        "universe": config.get("universe", {}),
        "benchmark_id": config["benchmark_id"],
        "price_dates": [str(daily.index.min().date()), str(daily.index.max().date())],
        "stocks": int(daily.shape[1]),
        "scores": scores,
        "ic": ic,
        "ic_summary": analysis.split_by_period(ic, periods),
        "quintiles": quintiles,
        "spread_summary": analysis.split_by_period(spread, periods),
        "decay": decay,
        "robustness": robustness,
        "trades": trades,
        "series": pd.DataFrame(series),
        "performance": performance,
        "cost_sensitivity": sensitivity,
        "stale_price_months": int((trades["stale_prices"] != "").sum()),
        "missing_returns": int(trades["missing_returns"].sum()),
    }
