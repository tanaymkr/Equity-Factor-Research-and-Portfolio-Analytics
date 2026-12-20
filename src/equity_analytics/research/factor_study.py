"""A factor study: signal analysis first, then a backtest with costs.

The signal is chosen by ``rules["signal"]["name"]``: ``momentum`` (12-1 price
momentum) or ``low_volatility`` (minus trailing daily volatility).
"""

from itertools import pairwise

import pandas as pd

from ..universe import history as index_history
from . import analysis, backtest, panel, signals


def _periods(index, test_from):
    test_from = pd.Timestamp(test_from)
    first, last = index.min(), index.max()
    return [
        ("Full period", first, last),
        ("In-sample", first, test_from - pd.Timedelta(days=1)),
        ("Test (held back)", test_from, last),
    ]


def point_in_time_mask(config, changes_path, dates, columns):
    """Membership on each date, rebuilt from the dated index changes."""
    history = index_history.load_changes(changes_path)
    former = set(config.get("universe", {}).get("former_members", []))
    if not former:
        raise ValueError(
            "The price config has no former members; build it with "
            "run_universe_history.py so the universe is point-in-time"
        )
    anchor = [c for c in columns if c not in former]
    periods = index_history.rebuild(anchor, history)
    dates = [d for d in dates if d.date().isoformat() >= history["reliable_from"]]
    mask = index_history.membership_matrix(dates, periods, history, columns)
    return mask, history


def coverage(mask, monthly):
    """How many members on each date had a price to trade on."""
    priced = monthly.reindex(mask.index).notna() & mask
    unpriced = sorted(c for c in mask.columns if mask[c].any() and not priced[c].any())
    return {
        "member_months": int(mask.values.sum()),
        "priced_member_months": int(priced.values.sum()),
        "members_never_priced": unpriced,
        "members_per_date": [int(mask.sum(axis=1).min()), int(mask.sum(axis=1).max())],
    }


SIGNALS = {"momentum", "low_volatility"}


def raw_signal(spec, daily, monthly, months=None):
    """The unstandardised signal at each month-end.

    ``months`` overrides the lookback for robustness checks.
    """
    name = spec["name"]
    if name == "momentum":
        lookback = months or spec["lookback_months"]
        return signals.momentum(monthly, lookback, spec["skip_months"])
    if name == "low_volatility":
        window = (months or spec["window_months"]) * 21
        minimum = int(window * spec["minimum_share"])
        return signals.low_volatility(daily, monthly.index, window, minimum)
    raise ValueError(f"Unknown signal {name}; use one of {sorted(SIGNALS)}")


def load(prices_csv, config_json, rules):
    """Prices, month-ends and point-in-time membership shared by the studies."""
    daily, benchmark, config = panel.load_prices(prices_csv, config_json)
    rebalance = panel.month_ends(benchmark)
    monthly = panel.prices_at(daily, rebalance)
    mask = history = None
    if rules.get("membership"):
        mask, history = point_in_time_mask(
            config, rules["membership"], monthly.index, monthly.columns
        )
    return daily, benchmark, config, rebalance, monthly, mask, history


def scored(raw, mask, rules):
    lo, hi = rules["signal"]["winsorise"]
    if mask is not None:
        raw = raw.loc[mask.index].where(mask)
    scores = signals.zscore(signals.winsorise(raw, lo, hi))
    return scores.loc[signals.valid_rows(scores, rules["analysis"]["minimum_names"])]


def run(prices_csv, config_json, rules):
    daily, benchmark, config, rebalance, monthly, mask, history = load(
        prices_csv, config_json, rules
    )
    s, a = rules["signal"], rules["analysis"]
    label = s.get("label", s["name"].replace("_", " ").capitalize())
    raw = raw_signal(s, daily, monthly)
    membership = None
    if mask is not None:
        membership = {
            "point_in_time_from": history["reliable_from"],
            "changes": len(history["changes"]),
            **coverage(mask, monthly),
        }
    scores = scored(raw, mask, rules)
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
        alt = scored(raw_signal(s, daily, monthly, lookback), mask, rules)
        alt = alt.reindex(scores.index)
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
        f"{label} (after costs)": trades["net_return"],
        f"{label} (before costs)": trades["gross_return"],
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
        "label": label,
        "universe": config.get("universe", {}),
        "membership": membership,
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
