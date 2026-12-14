"""Monthly top-quantile backtest with turnover and transaction costs.

At each rebalance date the portfolio buys the highest-scoring stocks in equal
weights and holds them to the next rebalance date. Weights drift with prices
during the month; trading back to equal weights costs ``cost_bps`` per side on
every rupee traded.
"""

import math
from itertools import pairwise

import pandas as pd


def _holding_returns(daily_prices, start, end, names):
    """Return of each name from ``start`` to ``end``.

    If a stock has no price on ``end`` (a suspension or vendor gap), its last
    price after ``start`` is used and the name is reported. A stock with no
    later price at all has no return and is left out of that month's average.
    """
    window = daily_prices.loc[
        (daily_prices.index > start) & (daily_prices.index <= end), names
    ]
    first = daily_prices.loc[start, names]
    last = (
        window.ffill().iloc[-1] if len(window) else pd.Series(index=names, dtype=float)
    )
    returns = last / first - 1
    stale = (
        [n for n in names if pd.isna(window[n].iloc[-1]) and pd.notna(last[n])]
        if len(window)
        else []
    )
    return returns, stale


def top_quantile(scores, prices_on_date, fraction):
    eligible = scores.dropna().index.intersection(prices_on_date.dropna().index)
    count = max(1, round(len(eligible) * fraction))
    return list(scores[eligible].sort_values(ascending=False).index[:count]), len(
        eligible
    )


def run(scores, daily_prices, rebalance_dates, fraction=0.2, cost_bps=20.0):
    """Simulate the strategy; one row per holding month.

    ``scores`` is indexed by rebalance date. Each holding month runs from one
    rebalance date to the next, so the last scored date is not traded.
    """
    if not 0 < fraction <= 1:
        raise ValueError("fraction must be in (0, 1]")
    if cost_bps < 0:
        raise ValueError("cost_bps cannot be negative")
    dates = [d for d in rebalance_dates if d in scores.index]
    rows, previous = [], pd.Series(dtype=float)
    for start, end in pairwise(dates):
        names, eligible = top_quantile(
            scores.loc[start], daily_prices.loc[start], fraction
        )
        if not names:
            continue
        target = pd.Series(1 / len(names), index=names)
        traded = target.sub(previous, fill_value=0).abs().sum()
        returns, stale = _holding_returns(daily_prices, start, end, names)
        held = returns.dropna()
        gross = float(held.mean()) if len(held) else float("nan")
        cost = traded * cost_bps / 10_000
        drifted = target[held.index] * (1 + held)
        previous = drifted / drifted.sum()
        rows.append(
            {
                "start": start,
                "end": end,
                "holdings": len(names),
                "eligible": eligible,
                "gross_return": gross,
                "turnover_one_way": traded / 2,
                "cost": cost,
                "net_return": (1 - cost) * (1 + gross) - 1,
                "names": ",".join(names),
                "stale_prices": ",".join(stale),
                "missing_returns": len(names) - len(held),
            }
        )
    return pd.DataFrame(rows).set_index("end")


def equal_weight_universe(scores, month_end_prices, rebalance_dates):
    """Equal-weighted return of every scored stock: the fair comparison."""
    dates = [d for d in rebalance_dates if d in scores.index]
    out = {}
    for start, end in pairwise(dates):
        names = scores.loc[start].dropna().index
        r = month_end_prices.loc[end, names] / month_end_prices.loc[start, names] - 1
        out[end] = r.mean()
    return pd.Series(out, name="equal_weight_universe")


def index_returns(benchmark, rebalance_dates):
    levels = benchmark.reindex(rebalance_dates)
    return (levels / levels.shift(1) - 1).dropna().rename("benchmark")


def performance(returns, risk_free=0.0, benchmark=None):
    """Annualised statistics of a monthly return series."""
    r = returns.dropna()
    n = len(r)
    if n == 0:
        raise ValueError("No returns to summarise")
    wealth = (1 + r).cumprod()
    annual = wealth.iloc[-1] ** (12 / n) - 1
    vol = r.std() * math.sqrt(12) if n > 1 else float("nan")
    drawdown = wealth / wealth.cummax().clip(lower=1) - 1
    stats = {
        "months": n,
        "total_return": float(wealth.iloc[-1] - 1),
        "annual_return": float(annual),
        "annual_volatility": float(vol),
        "sharpe": float((annual - risk_free) / vol) if vol and vol > 0 else None,
        "max_drawdown": float(min(drawdown.min(), 0.0)),
        "positive_months": float((r > 0).mean()),
    }
    if benchmark is not None:
        active = (r - benchmark.reindex(r.index)).dropna()
        te = active.std() * math.sqrt(12) if len(active) > 1 else float("nan")
        stats["active_return"] = float(active.mean() * 12)
        stats["tracking_error"] = float(te)
        stats["information_ratio"] = float(active.mean() * 12 / te) if te > 0 else None
        stats["months_beating_benchmark"] = float((active > 0).mean())
    return stats
