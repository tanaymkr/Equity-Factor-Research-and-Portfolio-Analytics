"""Report for the portfolio construction and risk study."""

import json
from html import escape
from pathlib import Path

from .charts import line_chart
from .factor_report import STYLE, num, pct, table


def write(result, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    result["levels"].to_csv(output / "daily_levels.csv", index_label="date")
    summary = {k: v for k, v in result.items() if k != "levels"}
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )
    (output / "report.html").write_text(render(result), encoding="utf-8")
    return output / "report.html"


def render(result):
    stats, bench = result["stats"], f"{result['benchmark_id']} index"
    levels = result["levels"]
    monthly = levels.groupby(levels.index.to_period("M")).tail(1)
    labels = [d.strftime("%b %Y") for d in monthly.index]
    shown = [
        ("Minimum variance (shrinkage)", "Min variance", "--series-1"),
        ("Equal weight", "Equal weight", "--series-3"),
        (bench, result["benchmark_id"], "--series-2"),
    ]
    chart = line_chart(
        [
            (short, color, [float(v) for v in monthly[name]])
            for name, short, color in shown
        ],
        labels,
        lambda v: f"{v:,.0f}",
        title="Growth of 1,000",
    )
    rows = []
    for name, s in stats.items():
        rows.append(
            [
                name,
                pct(s["annual_return"]),
                pct(s["annual_volatility"]),
                num(s["sharpe"]),
                pct(s["max_drawdown"]),
                num(s["beta"]),
                pct(s["var_95"], 2),
                pct(s["es_95"], 2),
                pct(s["es_99"], 2),
                pct(s.get("average_turnover"), 0) if "average_turnover" in s else "–",
                num(s.get("average_names"), 1) if "average_names" in s else "–",
            ]
        )
    periods = list(result["stress"])
    stress_rows = [
        [name, *(pct(result["stress"][p][name]) for p in periods)]
        for name in next(iter(result["stress"].values()))
    ]
    forecast_rows = [
        [
            name,
            pct(f["average_forecast"]),
            pct(f["average_realised"]),
            num(f["realised_over_forecast"]),
            pct(f["average_shrinkage"], 0),
        ]
        for name, f in result["forecast_check"].items()
    ]
    attribution_rows = []
    for name, a in result["attribution"].items():
        c = a["coefficients"]
        factor_cells = [
            f"{num(c[k]['value'])} (t {num(c[k]['t_stat'], 1)})"
            for k in c
            if k != "alpha"
        ]
        attribution_rows.append(
            [
                name,
                f"{pct(c['alpha']['annualised'])} (t {num(c['alpha']['t_stat'], 1)})",
                *factor_cells,
                num(a["r_squared"]),
            ]
        )
    factor_names = [
        k
        for k in next(iter(result["attribution"].values()))["coefficients"]
        if k != "alpha"
    ]
    mv = stats["Minimum variance (shrinkage)"]
    ew = stats["Equal weight"]
    shrink = result["forecast_check"]["Minimum variance (shrinkage)"][
        "average_shrinkage"
    ]
    schemes = [
        n
        for n in stats
        if n in result["forecast_check"] or n in {"Equal weight", "Inverse volatility"}
    ]
    mv_name = "Minimum variance (shrinkage)"
    complete = [
        values
        for values in result["stress"].values()
        if all(values[n] is not None for n in schemes)
    ]
    safest = bool(complete) and all(
        values[mv_name] == max(values[n] for n in schemes) for values in complete
    )
    worst = min(schemes, key=lambda n: stats[n]["annual_return"])
    beat = [
        n
        for n in schemes
        if stats[n]["annual_return"] > stats["Equal-weight members"]["annual_return"]
    ]
    parts = [
        (
            f"Minimum variance cut volatility from {pct(ew['annual_volatility'])} "
            f"(equal weight) to {pct(mv['annual_volatility'])}, against "
            f"{pct(stats[bench]['annual_volatility'])} for the {escape(bench)}, with a "
            f"return of {pct(mv['annual_return'])} against {pct(stats[bench]['annual_return'])}."
        )
    ]
    if safest:
        parts.append("It lost least of the five schemes in every stress period.")
    parts.append(
        f"The weakest scheme was {escape(worst)} ({pct(stats[worst]['annual_return'])} a year)."
    )
    parts.append(
        "No scheme beat simply owning every member in equal weights "
        f"({pct(stats['Equal-weight members']['annual_return'])})."
        if not beat
        else f"{escape(', '.join(beat))} beat owning every member in equal weights."
    )
    parts.append(
        f"Shrinkage averaged {pct(shrink, 0)}, so the shrinkage and sample "
        "covariance versions of minimum variance are "
        + ("almost identical." if shrink < 0.15 else "noticeably different.")
    )
    conclusion = " ".join(parts)
    r = result["rules"]
    names = [n.lower() for n in result.get("spread_studies", [])]
    studies = (
        ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else "".join(names)
    )
    if names == ["momentum", "low volatility"]:
        studies = "momentum and\nlow-volatility"
    returns_text = (
        "Total returns (dividends reinvested); the index is a price index."
        if result.get("return_basis") == "total"
        else "Price returns (dividends excluded)."
    )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Portfolio study</title><style>{STYLE}</style></head><body><main>
<h1>Portfolio construction and risk</h1>
<p class="sub">Five weighting schemes on one composite signal · point-in-time
Nifty 100 · {escape(result["start"])} to {escape(result["end"])} ·
{result["months"]} monthly rebalances · {r["costs"]["bps_per_side"]} bps per side</p>
<div class="card"><b>Conclusion.</b> {conclusion}</div>
<div class="card">{chart}</div>
<h2>Return and risk (daily data, after costs)</h2>
<div class="card">{table(["Scheme", "Return a year", "Volatility", "Sharpe", "Max drawdown", "Beta", "VaR 95%", "ES 95%", "ES 99%", "Turnover a month", "Names"], rows)}</div>
<p>VaR and ES are one-day historical losses: VaR 95% is the loss exceeded on 5%
of days, and ES the average loss on those days.</p>
<h2>Stress periods</h2>
<div class="card">{table(["Scheme", *periods], stress_rows)}</div>
<h2>Did the risk model forecast risk correctly?</h2>
<p>At each rebalance the covariance matrix gives a forecast of the portfolio's
volatility; this compares it with the volatility over the following month.</p>
<div class="card">{table(["Scheme", "Forecast volatility", "Realised volatility", "Realised ÷ forecast", "Shrinkage"], forecast_rows)}</div>
<h2>Attribution</h2>
<p>Monthly excess returns regressed on the market (NIFTY 100 minus the
risk-free rate) and the top-minus-bottom-fifth spreads of the {escape(studies)} studies. Coefficients are exposures; alpha is what is left.</p>
<div class="card">{table(["Scheme", "Alpha a year", *factor_names, "R²"], attribution_rows)}</div>
<h2>Method</h2><div class="card"><ul>
<li><b>Signal:</b> {escape(r["_signals_note"])}</li>
<li><b>Schemes:</b> {escape(r["_schemes_note"])}</li>
<li><b>Limits:</b> {escape(r["construction"]["_note"])}</li>
<li><b>Simulation:</b> daily, holding fixed shares between month-end
rebalances, with {r["costs"]["bps_per_side"]} bps per side on every rupee traded.
{returns_text}</li>
<li><b>Universe:</b> Nifty 100 members on each date from
{escape(result["point_in_time_from"])}.</li></ul></div>
<p class="sub">Downloads: <a href="daily_levels.csv">daily levels</a> ·
<a href="summary.json">summary</a></p>
</main></body></html>"""
