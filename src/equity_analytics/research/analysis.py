"""Signal analysis: does a score predict next month's returns?

Run before any backtest. A signal with no information coefficient is not worth
turning into a portfolio.
"""

import math

import pandas as pd


def information_coefficient(scores, returns, minimum=20):
    """Spearman rank correlation of scores with returns, one value per date.

    Dates with fewer than ``minimum`` stocks having both values are skipped.
    """
    values = {}
    for date in scores.index:
        pair = pd.concat([scores.loc[date], returns.loc[date]], axis=1).dropna()
        if len(pair) >= minimum:
            ranked = pair.rank()
            values[date] = ranked.iloc[:, 0].corr(ranked.iloc[:, 1])
    return pd.Series(values, dtype=float, name="ic")


def summarise(series):
    """Mean, volatility, t-statistic and hit rate of a monthly series."""
    clean = series.dropna()
    n = len(clean)
    if n < 2:
        return {"months": n, "mean": None, "std": None, "t_stat": None, "hit": None}
    std = clean.std()
    return {
        "months": n,
        "mean": float(clean.mean()),
        "std": float(std),
        "t_stat": float(clean.mean() / std * math.sqrt(n)) if std > 0 else None,
        "hit": float((clean > 0).mean()),
    }


def quantile_returns(scores, returns, quantiles=5, minimum=20):
    """Equal-weighted average return of each score quantile, per date.

    Quantile 1 holds the lowest scores and quantile ``quantiles`` the highest.
    """
    rows = {}
    for date in scores.index:
        pair = pd.concat([scores.loc[date], returns.loc[date]], axis=1).dropna()
        if len(pair) < minimum:
            continue
        buckets = pd.qcut(pair.iloc[:, 0].rank(method="first"), quantiles, labels=False)
        rows[date] = pair.iloc[:, 1].groupby(buckets + 1).mean()
    table = pd.DataFrame(rows).T
    table.columns = [f"Q{int(c)}" for c in table.columns]
    return table


def ic_decay(scores, month_end_prices, horizons=range(1, 7), minimum=20):
    """Mean IC of today's score against the return h months ahead.

    Horizon 1 is next month's return; horizon h is the single month that
    starts h-1 months after the score date. A slowly decaying signal can be
    traded less often.
    """
    out = {}
    for h in horizons:
        start = month_end_prices.shift(-(h - 1))
        end = month_end_prices.shift(-h)
        ic = information_coefficient(scores, end / start - 1, minimum)
        out[h] = summarise(ic)
    return out


def split_by_period(series, boundaries):
    """Summaries of a monthly series in consecutive periods.

    ``boundaries`` are (label, first_date, last_date) with inclusive ISO dates.
    """
    return {
        label: summarise(series.loc[first:last]) for label, first, last in boundaries
    }
