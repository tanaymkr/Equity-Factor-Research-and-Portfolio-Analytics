"""Rules-based factor indices on the point-in-time Nifty 100.

A methodology file fixes every rule: eligibility, the signal, selection with
a buffer, weighting, caps and the review calendar. Each review uses data up
to a reference date, the last session of the month before the effective
month, and the new weights apply from the close of the last session of the
effective month. That gap stops the index from trading on information it
would not have had when the changes were announced.
"""

import json
from pathlib import Path

import pandas as pd

from . import daily, factor_study, panel, risk, signals, weights


def load_methodology(path):
    m = json.loads(Path(path).read_text(encoding="utf-8"))
    if m.get("schema_version") != 1:
        raise ValueError("Unsupported index methodology schema")
    sel, wt = m["selection"], m["weighting"]
    if not 0 < sel["constituents"] <= sel["buffer_rank"]:
        raise ValueError("Require 0 < constituents <= buffer_rank")
    if wt["method"] not in {"equal", "inverse_volatility"}:
        raise ValueError("Weighting must be equal or inverse_volatility")
    if not 0 < wt["cap"] <= 1 or wt["cap"] * sel["constituents"] < 1:
        raise ValueError("The cap is too low for the number of constituents")
    months = m["review"]["effective_months"]
    if not months or any(not 1 <= x <= 12 for x in months):
        raise ValueError("Effective months must be calendar months 1-12")
    return m


def review_dates(benchmark, months):
    """[(reference_date, effective_date)] for every review in the data."""
    sessions = pd.Series(benchmark.index, index=benchmark.index)
    last = sessions.groupby(sessions.index.to_period("M")).max()
    out = []
    for period, effective in last.items():
        if period.month in months and period - 1 in last.index:
            if effective == benchmark.index[-1]:
                continue  # the month may not be complete
            out.append((last[period - 1], effective))
    return out


def liquid(prices, volume, reference, sessions, min_share):
    """Stocks that traded on at least ``min_share`` of recent sessions."""
    window_index = prices.index[prices.index <= reference][-sessions:]
    traded = (prices.loc[window_index].notna()) & (volume.loc[window_index] > 0)
    return traded.mean() >= min_share


def select(scores, previous, size, buffer_rank):
    """Top ``size`` by score, keeping current constituents ranked within
    ``buffer_rank`` so the index does not churn on small rank changes."""
    ranked = scores.dropna().sort_values(ascending=False)
    rank = pd.Series(range(1, len(ranked) + 1), index=ranked.index)
    keep = [c for c in previous if c in rank.index and rank[c] <= buffer_rank]
    keep = sorted(keep, key=lambda c: rank[c])[:size]
    fill = [c for c in ranked.index if c not in keep][: size - len(keep)]
    return keep + fill


def build(prices_csv, config_json, methodology):
    m = methodology
    rules = {
        "signal": m["signal"],
        "analysis": {"minimum_names": m["selection"]["minimum_eligible"]},
        "membership": m["universe"]["membership"],
    }
    prices, benchmark, config, _, monthly, _, history = factor_study.load(
        prices_csv, config_json, rules
    )
    volume = panel.load_prices(prices_csv, config_json, field="volume")[0]
    raw_all = factor_study.raw_signal(m["signal"], prices, monthly)
    reviews = [
        (ref, eff)
        for ref, eff in review_dates(benchmark, m["review"]["effective_months"])
        if ref.date().isoformat() >= history["reliable_from"]
    ]
    columns = prices.columns
    mask, _ = factor_study.point_in_time_mask(
        config, m["universe"]["membership"], [r for r, _ in reviews], columns
    )
    # NSE announces Nifty 100 changes about a month ahead, so changes taking
    # effect on the review date are already known on the reference date: a
    # stock leaving the parent index that day is not eligible.
    mask_eff, _ = factor_study.point_in_time_mask(
        config, m["universe"]["membership"], [e for _, e in reviews], columns
    )
    lo, hi = m["signal"]["winsorise"]
    vol_window = m["weighting"].get("volatility_months", 12) * 21
    vol = -signals.low_volatility(
        prices, [r for r, _ in reviews], vol_window, int(vol_window * 0.8)
    )
    schedule, reviews_out, previous = [], [], []
    for ref, eff in reviews:
        if ref not in raw_all.index:
            continue
        members = mask.loc[ref] & mask_eff.loc[eff]
        ok = members & prices.loc[ref].notna()
        ok &= liquid(
            prices,
            volume,
            ref,
            m["universe"]["liquidity_sessions"],
            m["universe"]["liquidity_min_share"],
        )
        raw = raw_all.loc[ref].where(ok)
        if raw.notna().sum() < m["selection"]["minimum_eligible"]:
            continue
        z = signals.zscore(signals.winsorise(raw.to_frame().T, lo, hi)).iloc[0]
        names = select(
            z, previous, m["selection"]["constituents"], m["selection"]["buffer_rank"]
        )
        names = [n for n in names if pd.notna(prices[n].loc[:eff].ffill().iloc[-1])]
        if m["weighting"]["method"] == "equal":
            w = weights.cap_weights(weights.equal(names), m["weighting"]["cap"])
        else:
            w = weights.inverse_volatility(vol.loc[ref, names], m["weighting"]["cap"])
        schedule.append((eff, w))
        added = sorted(set(names) - set(previous))
        removed = sorted(set(previous) - set(names))
        reviews_out.append(
            {
                "reference_date": ref.date().isoformat(),
                "effective_date": eff.date().isoformat(),
                "eligible": int(raw.notna().sum()),
                "constituents": len(names),
                "added": added,
                "removed": removed,
                "weights": {
                    k: round(float(v), 6)
                    for k, v in w.sort_values(ascending=False).items()
                },
            }
        )
        previous = names
    if not schedule:
        raise ValueError("No review had enough eligible stocks")
    gross = daily.simulate(prices, schedule, 0.0, m["base_value"])
    net = daily.simulate(prices, schedule, m["costs"]["bps_per_side"], m["base_value"])
    start = schedule[0][0]
    bench = daily.rebased(benchmark, start, m["base_value"]).reindex(
        gross["levels"].index
    )
    bench_r = bench.pct_change().dropna()
    rf = m["risk_free_rate"]
    stats = {
        "Index": risk.daily_risk(gross["returns"], bench_r, rf),
        "Index after costs": risk.daily_risk(net["returns"], bench_r, rf),
        f"{config['benchmark_id']} index": risk.daily_risk(bench_r, bench_r, rf),
    }
    levels = pd.DataFrame(
        {
            "index": gross["levels"],
            "index_after_costs": net["levels"],
            "benchmark": bench,
        }
    )
    calendar = {}
    for year, frame in levels.groupby(levels.index.year):
        prev = levels.loc[: f"{year - 1}-12-31"]
        base = prev.iloc[-1] if len(prev) else frame.iloc[0]
        calendar[int(year)] = (frame.iloc[-1] / base - 1).to_dict()
    return {
        "methodology": m,
        "benchmark_id": config["benchmark_id"],
        "levels": levels,
        "reviews": reviews_out,
        "resets": gross["resets"],
        "stats": stats,
        "calendar_returns": calendar,
        "stale_valuations": gross["stale_valuations"],
        "average_turnover": float(gross["resets"]["turnover_one_way"].iloc[1:].mean()),
    }
