"""Cross-sectional signals on month-end prices.

Each signal returns a table with one row per rebalance date and one column per
stock, using only prices on or before that date.
"""


def momentum(month_end_prices, lookback=12, skip=1):
    """Return over ``lookback`` months, excluding the most recent ``skip``.

    The standard 12-1 momentum at month-end t is P(t-1) / P(t-12) - 1. The
    latest month is skipped because one-month returns tend to reverse, which
    would dilute the signal. Both prices must exist; nothing is filled.
    """
    if not 0 <= skip < lookback:
        raise ValueError("Require 0 <= skip < lookback")
    recent = month_end_prices.shift(skip)
    past = month_end_prices.shift(lookback)
    return recent / past - 1


def low_volatility(daily_prices, dates, window=252, min_obs=200):
    """Minus the annualised volatility of daily returns over ``window`` sessions.

    Higher scores mean calmer stocks. A stock needs ``min_obs`` daily returns
    in the window; returns are not computed across missing prices.
    """
    returns = daily_prices / daily_prices.shift(1) - 1
    vol = returns.rolling(window, min_periods=min_obs).std() * (252**0.5)
    return -vol.reindex(dates)


def winsorise(scores, lower=0.01, upper=0.99):
    """Clip each date's scores to its own percentiles, limiting outliers."""
    lo = scores.quantile(lower, axis=1)
    hi = scores.quantile(upper, axis=1)
    return scores.clip(lo, hi, axis=0)


def zscore(scores):
    """Standardise each date's scores to mean 0 and standard deviation 1."""
    mean = scores.mean(axis=1)
    std = scores.std(axis=1)
    return scores.sub(mean, axis=0).div(std.where(std > 0), axis=0)


def standardised_momentum(month_end_prices, lookback=12, skip=1):
    return zscore(winsorise(momentum(month_end_prices, lookback, skip)))


def forward_returns(month_end_prices, horizon=1, lag=0):
    """Return from month-end t+lag to t+lag+horizon, aligned to row t."""
    start = month_end_prices.shift(-lag)
    end = month_end_prices.shift(-(lag + horizon))
    return end / start - 1


def valid_rows(scores, minimum):
    """Rebalance dates with at least ``minimum`` scored stocks."""
    counts = scores.notna().sum(axis=1)
    return scores.index[counts >= minimum]


def rank_within(scores):
    return scores.rank(axis=1, pct=True)
