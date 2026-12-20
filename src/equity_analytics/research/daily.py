"""Daily simulation of a portfolio or index that is reset to target weights.

Weights are set at the close of each effective date. Between resets the
portfolio holds a fixed number of shares, so weights drift with prices.
Trading back to target costs ``cost_bps`` per side on every rupee traded,
charged at the reset.

Valuation uses the last traded price when a stock has no price on a day (a
suspension or vendor gap), as index providers do; the number of such stale
valuations is reported. A stock is never bought without a price on or before
the effective date.
"""

import pandas as pd


def simulate(prices, schedule, cost_bps=0.0, base=1000.0):
    """Return daily levels, returns and a record of each reset.

    ``schedule`` is a list of (effective_date, weights) with weights a Series
    summing to 1 over instruments in ``prices``. Levels start at ``base`` on
    the first effective date.
    """
    if not schedule:
        raise ValueError("The schedule is empty")
    if cost_bps < 0:
        raise ValueError("cost_bps cannot be negative")
    dates = [pd.Timestamp(d) for d, _ in schedule]
    if dates != sorted(set(dates)):
        raise ValueError("Effective dates must be increasing and unique")
    valuation = prices.ffill()
    stale = prices.isna() & valuation.notna()
    index = prices.index[prices.index >= dates[0]]
    resets = dict(zip(dates, (w for _, w in schedule), strict=True))
    level, shares, records = base, None, []
    levels, stale_days = {}, 0
    for day in index:
        p = valuation.loc[day]
        if shares is not None:
            level = float((shares * p[shares.index]).sum())
            stale_days += int(stale.loc[day, shares.index].sum())
        if day in resets:
            target = resets[day]
            target = target[target > 0]
            if abs(target.sum() - 1) > 1e-6:
                raise ValueError(f"Weights on {day.date()} do not sum to 1")
            missing = [c for c in target.index if pd.isna(p.get(c))]
            if missing:
                raise ValueError(f"No price on {day.date()} for {missing}")
            if shares is None:
                drifted = pd.Series(dtype=float)
            else:
                value = shares * p[shares.index]
                drifted = value / value.sum()
            traded = float(target.sub(drifted, fill_value=0).abs().sum())
            cost = traded * cost_bps / 10_000
            level *= 1 - cost
            shares = target * level / p[target.index]
            records.append(
                {
                    "date": day,
                    "names": len(target),
                    "turnover_one_way": traded / 2,
                    "cost": cost,
                    "max_weight": float(target.max()),
                }
            )
        levels[day] = level
    levels = pd.Series(levels, name="level")
    return {
        "levels": levels,
        "returns": levels.pct_change().dropna(),
        "resets": pd.DataFrame(records).set_index("date"),
        "stale_valuations": stale_days,
    }


def rebased(series, start, base=1000.0):
    """A price series rebased to ``base`` on ``start``."""
    s = series.loc[start:].dropna()
    return s / s.iloc[0] * base
