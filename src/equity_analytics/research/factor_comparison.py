"""Every factor side by side, over the same months and on the same returns.

Each study runs with its own fixed rules, except that all use total returns
(dividends reinvested). Results are then cut to the holding months that every
factor covers, so the comparison is like for like. Each factor's portfolio is
compared with the equal-weighted portfolio of the stocks it could score.
"""

import json
from pathlib import Path

import pandas as pd

from ..fundamentals.store import read_table
from . import analysis, backtest, factor_study, fundamentals


def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def average_rank_correlation(scores, dates):
    """Mean over ``dates`` of the cross-sectional Spearman correlation matrix."""
    labels = list(scores)
    total, count = None, 0
    for d in dates:
        frame = pd.DataFrame({k: scores[k].loc[d] for k in labels})
        corr = frame.corr(method="spearman", min_periods=30)
        if corr.isna().any().any():
            continue
        total = corr if total is None else total + corr
        count += 1
    if not count:
        raise ValueError("No date has enough stocks scored on every factor")
    return total / count, count


def run(prices_csv, config_json, rule_paths, statements=None):
    studies = {}
    for path in rule_paths:
        rules = {**_load(path), "return_basis": "total"}
        result = factor_study.run(prices_csv, config_json, rules, statements=statements)
        studies[result["label"]] = result
    # The window starts with the multi-factor composite (or, without one, the
    # latest-starting factor); a factor that starts later is shown from its
    # own first month and flagged.
    starts = {k: r["ic"].index.min() for k, r in studies.items()}
    first = starts.get("Multi-factor", max(starts.values()))
    last = min(r["ic"].index.max() for r in studies.values())
    any_study = next(iter(studies.values()))
    rf = any_study["rules"]["risk_free_rate"]
    benchmark = f"{any_study['benchmark_id']} index"
    rows, spreads, growth = {}, {}, {}
    for label, r in studies.items():
        ic = r["ic"].loc[first:last]
        q = r["quintiles"].loc[first:last]
        spread = q[q.columns[-1]] - q[q.columns[0]]
        net = r["trades"]["net_return"].loc[first:last]
        universe = r["series"]["Equal-weight universe"].loc[first:last]
        rows[label] = {
            "signal": r["rules"]["signal"]["name"],
            "months": len(ic),
            "starts_later": bool(starts[label] > first),
            "own_window": [
                str(r["ic"].index.min().date()),
                str(r["ic"].index.max().date()),
            ],
            "ic": analysis.summarise(ic),
            "spread": analysis.summarise(spread),
            "portfolio": backtest.performance(net, rf, universe),
            "universe": backtest.performance(universe, rf),
            "turnover": float(r["trades"]["turnover_one_way"].loc[first:last].mean()),
            "holdings": float(r["trades"]["holdings"].loc[first:last].mean()),
            "signal_coverage": r["signal_coverage"],
        }
        spreads[label] = spread
        growth[label] = net
    index = any_study["series"][benchmark].loc[first:last]
    growth["Equal-weight universe"] = studies[
        max(studies, key=lambda k: studies[k]["signal_coverage"])
    ]["series"]["Equal-weight universe"].loc[first:last]
    growth[benchmark] = index
    # Signal dates whose holding month is inside the common window.
    ends = {
        label: dict(zip(r["trades"]["start"], r["trades"].index, strict=True))
        for label, r in studies.items()
    }
    common = sorted(
        set.intersection(
            *(
                {d for d, e in ends[label].items() if first <= e <= last}
                for label in studies
                if not rows[label]["starts_later"]
            )
        )
    )
    full = [k for k in studies if not rows[k]["starts_later"]]
    score_corr, corr_months = average_rank_correlation(
        {label: studies[label]["scores"] for label in full}, common
    )
    spread_corr = pd.DataFrame({k: spreads[k] for k in full}).corr()
    statement_notes = next(
        (r["statement_notes"] for r in studies.values() if r.get("statement_notes")),
        None,
    )
    checks = None
    paths = [
        factor_study.statements_settings(r["rules"]["signal"]) for r in studies.values()
    ]
    settings_path = next((p for p in paths if p), None)
    if settings_path:
        settings = fundamentals.load_settings(settings_path)
        table = read_table(statements or settings["statements"])
        actions_csv = Path(prices_csv).parent / "corporate_actions.csv"
        actions = (
            pd.read_csv(actions_csv, encoding="utf-8-sig")
            if actions_csv.exists()
            else None
        )
        companies = sorted(set(table["instrument_id"]))
        factors, _ = fundamentals.share_basis(table, actions, companies)
        checks = fundamentals.dividend_check(table, actions, factors)
    return {
        "window": [str(first.date()), str(last.date())],
        "months": len(pd.DataFrame({k: spreads[k] for k in full}).dropna()),
        "benchmark": benchmark,
        "index": backtest.performance(index, rf),
        "rows": rows,
        "score_correlation": score_corr,
        "score_correlation_months": corr_months,
        "spread_correlation": spread_corr,
        "growth": pd.DataFrame(growth),
        "statement_notes": statement_notes,
        "dividend_check": checks,
        "risk_free_rate": rf,
        "studies": studies,
    }
