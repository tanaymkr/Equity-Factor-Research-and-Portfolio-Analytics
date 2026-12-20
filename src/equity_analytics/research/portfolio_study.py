"""Portfolio construction and risk: one signal, several ways to weight it.

The signal is the average of the standardised momentum and low-volatility
scores. Each scheme turns it into holdings at every month-end; the schemes
are simulated daily with costs and compared on return, risk, drawdowns,
stress periods and factor exposures.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import daily, factor_study, risk, signals, weights

SCHEMES = {"equal", "inverse_volatility", "minimum_variance", "mean_variance"}


def _load_rules(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def composite_scores(daily_prices, monthly, mask, specs, context=None):
    """Average of each signal's standardised score; all must exist."""
    parts = []
    for spec in specs:
        raw = factor_study.raw_signal(spec, daily_prices, monthly, context=context)
        raw = raw.loc[mask.index].where(mask)
        lo, hi = spec["winsorise"]
        parts.append(signals.zscore(signals.winsorise(raw, lo, hi)))
    stacked = sum(parts) / len(parts)
    return signals.zscore(
        stacked.where(np.logical_and.reduce([p.notna() for p in parts]))
    )


def covariance_inputs(returns, date, names, window, min_share):
    """Daily returns for the covariance window, keeping well-covered names."""
    past = returns.loc[:date].iloc[-window:][names]
    keep = past.columns[past.notna().mean() >= min_share]
    clean = past[keep].dropna()
    return clean


def target_weights(scheme, scores, returns, date, cfg):
    ranked = scores.dropna().sort_values(ascending=False)
    cap = cfg["cap"]
    if scheme["method"] == "equal":
        return weights.equal(ranked.index[: scheme["names"]]), None
    if scheme["method"] == "inverse_volatility":
        names = list(ranked.index[: scheme["names"]])
        past = returns.loc[:date].iloc[-cfg["covariance_sessions"] :][names]
        vol = past.std() * np.sqrt(252)
        return weights.inverse_volatility(vol.dropna(), cap), None
    pool = list(ranked.index[: scheme.get("names", len(ranked))])
    window = covariance_inputs(
        returns, date, pool, cfg["covariance_sessions"], cfg["covariance_min_share"]
    )
    if window.shape[1] * cap < 1 or len(window) < cfg["covariance_min_days"]:
        raise ValueError(f"Too little history for covariance on {date.date()}")
    if scheme["covariance"] == "ledoit_wolf":
        cov, shrink = weights.ledoit_wolf(window)
    else:
        cov, shrink = weights.sample_covariance(window), 0.0
    if scheme["method"] == "minimum_variance":
        w = weights.minimum_variance(cov, cap)
    else:
        w = weights.mean_variance(ranked, cov, scheme["risk_aversion"], cap)
    forecast = weights.portfolio_volatility(w, cov)
    return w, {"forecast_volatility": forecast, "shrinkage": shrink}


def run(prices_csv, config_json, rules):
    specs = [_load_rules(p)["signal"] for p in rules["signals"]]
    basis = rules.get("return_basis", "price")
    base = {
        "membership": rules["membership"],
        "signal": specs[0],
        "analysis": {},
        "return_basis": basis,
    }
    prices, benchmark, config, rebalance, monthly, mask, history = factor_study.load(
        prices_csv, config_json, base
    )
    context = factor_study.SignalContext(prices_csv, config_json, monthly.index, mask)
    scores = composite_scores(prices, monthly, mask, specs, context)
    scores = scores.where(monthly.reindex(scores.index).notna())  # must be tradable
    scores = scores.loc[signals.valid_rows(scores, rules["minimum_names"])]
    returns = prices / prices.shift(1) - 1
    dates = list(scores.index)
    cfg = rules["construction"]
    out, forecasts = {}, {}
    for scheme in rules["schemes"]:
        if scheme["method"] not in SCHEMES:
            raise ValueError(f"Unknown scheme {scheme['method']}")
        schedule, notes = [], []
        for d in dates[:-1]:
            w, note = target_weights(scheme, scores.loc[d], returns, d, cfg)
            schedule.append((d, w))
            if note:
                notes.append({"date": d, **note})
        sim = daily.simulate(prices, schedule, rules["costs"]["bps_per_side"])
        out[scheme["label"]] = sim
        if notes:
            forecasts[scheme["label"]] = pd.DataFrame(notes).set_index("date")

    start, end = dates[0], dates[-1]
    bench_level = daily.rebased(benchmark, start).loc[:end]
    universe_schedule = [
        (d, weights.equal(scores.loc[d].dropna().index)) for d in dates[:-1]
    ]
    universe = daily.simulate(prices, universe_schedule, 0.0)
    series = {name: sim["returns"].loc[:end] for name, sim in out.items()}
    series["Equal-weight members"] = universe["returns"].loc[:end]
    series[f"{config['benchmark_id']} index"] = bench_level.pct_change().dropna()
    bench_r = series[f"{config['benchmark_id']} index"]
    rf = rules["risk_free_rate"]
    stats = {name: risk.daily_risk(r, bench_r, rf) for name, r in series.items()}
    for name, sim in out.items():
        stats[name]["average_turnover"] = float(
            sim["resets"]["turnover_one_way"].iloc[1:].mean()
        )
        stats[name]["average_names"] = float(sim["resets"]["names"].mean())
        stats[name]["average_max_weight"] = float(sim["resets"]["max_weight"].mean())

    # Stress periods: fixed historical events plus the index's own worst fall.
    peak, trough, _ = risk.worst_drawdown_window(bench_level)
    windows = [(w["label"], w["start"], w["end"]) for w in rules["stress_windows"]]
    windows.append(
        (
            f"Largest {config['benchmark_id']} fall ({peak.date()} to {trough.date()})",
            peak + pd.Timedelta(days=1),
            trough,
        )
    )
    stress = {
        label: {name: risk.window_return(r, a, b) for name, r in series.items()}
        for label, a, b in windows
    }

    # Did the risk model's forecast match the volatility that followed?
    forecast_check = {}
    for name, f in forecasts.items():
        r = out[name]["returns"]
        realised = []
        for d, nxt in zip(f.index[:-1], f.index[1:], strict=True):
            window = r.loc[(r.index > d) & (r.index <= nxt)]
            realised.append(window.std() * np.sqrt(252) if len(window) > 5 else np.nan)
        f = f.iloc[:-1].assign(realised_volatility=realised).dropna()
        forecast_check[name] = {
            "average_forecast": float(f["forecast_volatility"].mean()),
            "average_realised": float(f["realised_volatility"].mean()),
            "realised_over_forecast": float(
                f["realised_volatility"].mean() / f["forecast_volatility"].mean()
            ),
            "average_shrinkage": float(f["shrinkage"].mean()),
        }

    # Attribution: monthly excess returns on market and factor spreads.
    month_ends = [d for d in rebalance if start <= d <= end]
    spreads = {}
    for path in rules.get("attribution", rules["signals"]):
        r = _load_rules(path)
        if "return_basis" in rules:
            r = {**r, "return_basis": basis}
        study = factor_study.run(prices_csv, config_json, r)
        q = study["quintiles"]
        spreads[f"{r['signal']['label']} spread"] = q[q.columns[-1]] - q[q.columns[0]]
    rf_m = (1 + rf) ** (1 / 12) - 1
    bench_m = bench_level.reindex(month_ends).pct_change().dropna()
    factors = pd.DataFrame({"Market": bench_m - rf_m, **spreads}).dropna()
    attribution = {}
    for name in [*out, "Equal-weight members"]:
        level = (1 + series[name]).cumprod()
        level = pd.concat([pd.Series([1.0], index=[start]), level])
        m = level.reindex(month_ends).pct_change().dropna() - rf_m
        reg = risk.regression(m, factors)
        reg["coefficients"]["alpha"]["annualised"] = (
            reg["coefficients"]["alpha"]["value"] * 12
        )
        attribution[name] = reg

    levels = pd.DataFrame(
        {name: (1 + r).cumprod() * 1000 for name, r in series.items()}
    )
    levels = pd.concat(
        [pd.DataFrame(1000.0, index=[start], columns=levels.columns), levels]
    )
    return {
        "rules": rules,
        "return_basis": basis,
        "spread_studies": [n.removesuffix(" spread") for n in spreads],
        "benchmark_id": config["benchmark_id"],
        "start": str(start.date()),
        "end": str(end.date()),
        "months": len(dates) - 1,
        "stats": stats,
        "stress": stress,
        "forecast_check": forecast_check,
        "attribution": attribution,
        "levels": levels,
        "point_in_time_from": history["reliable_from"],
    }
