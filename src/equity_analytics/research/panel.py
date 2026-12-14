"""Monthly research panels built from the price pipeline's output.

Prices are read from ``prices.csv`` written by ``run_price_pipeline.py``, so
the corporate-action corrections are already applied. Missing prices stay
missing: a stock without a price on a rebalance date has no value there.
"""

import json
from pathlib import Path

import pandas as pd


def load_prices(prices_csv, config_json, field="close"):
    """Return (wide price table, benchmark series, configuration).

    The table has one row per benchmark trading date and one column per
    equity. Rows on dates when the benchmark has no price are dropped, so
    month-ends always fall on real index sessions.
    """
    config = json.loads(Path(config_json).read_text(encoding="utf-8"))
    raw = pd.read_csv(prices_csv, encoding="utf-8-sig", parse_dates=["date"])
    if field not in raw.columns:
        raise ValueError(f"prices.csv has no {field} column")
    wide = raw.pivot(index="date", columns="instrument_id", values=field).sort_index()
    benchmark_id = config["benchmark_id"]
    if benchmark_id not in wide.columns:
        raise ValueError(f"Benchmark {benchmark_id} is missing from prices.csv")
    benchmark = wide.pop(benchmark_id).dropna()
    equities = [
        i["instrument_id"] for i in config["instruments"] if i["kind"] == "equity"
    ]
    # Configured equities with no prices at all (for example delisted
    # securities the vendor no longer serves) stay as empty columns, so they
    # are visibly missing rather than silently dropped.
    return wide.reindex(index=benchmark.index, columns=equities), benchmark, config


def month_ends(benchmark):
    """Last benchmark session of every completed calendar month.

    A month counts as completed only if the benchmark has traded in a later
    month, so a partial final month is never used as a rebalance date.
    """
    dates = pd.Series(benchmark.index, index=benchmark.index)
    last = dates.groupby(dates.index.to_period("M")).max()
    return pd.DatetimeIndex(last.iloc[:-1].values, name="date")


def prices_at(prices, dates):
    """Prices on exactly these dates (missing values stay missing)."""
    return prices.reindex(dates)
