"""Factsheet, levels and review history of a factor index."""

import json
from html import escape
from pathlib import Path

from .charts import line_chart
from .factor_report import STYLE, num, pct, table


def write(result, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    result["levels"].to_csv(output / "levels.csv", index_label="date")
    (output / "reviews.json").write_text(
        json.dumps(result["reviews"], indent=2), encoding="utf-8"
    )
    summary = {
        "name": result["methodology"]["name"],
        "start": str(result["levels"].index[0].date()),
        "end": str(result["levels"].index[-1].date()),
        "stats": result["stats"],
        "calendar_returns": {str(k): v for k, v in result["calendar_returns"].items()},
        "average_turnover": result["average_turnover"],
        "stale_valuations": result["stale_valuations"],
        "reviews": len(result["reviews"]),
    }
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    (output / "report.html").write_text(render(result), encoding="utf-8")
    return output / "report.html"


def render(result):
    m = result["methodology"]
    levels = result["levels"]
    stats = result["stats"]
    bench_name = f"{result['benchmark_id']} index"
    idx, bench = stats["Index"], stats[bench_name]
    # Month-end points keep the chart light.
    monthly = levels.groupby(levels.index.to_period("M")).tail(1)
    labels = [d.strftime("%b %Y") for d in monthly.index]
    chart = line_chart(
        [
            (m["short_name"], "--series-1", [float(v) for v in monthly["index"]]),
            (
                result["benchmark_id"],
                "--series-2",
                [float(v) for v in monthly["benchmark"]],
            ),
        ],
        labels,
        lambda v: f"{v:,.0f}",
        title=f"{m['name']} and {bench_name}, base 1,000",
    )
    tiles = (
        '<div class="tiles">'
        f'<div class="card tile"><b>{pct(idx["annual_return"])}</b><span>Return a '
        f"year (index {pct(bench['annual_return'])})</span></div>"
        f'<div class="card tile"><b>{pct(idx["annual_volatility"])}</b><span>'
        f"Volatility (index {pct(bench['annual_volatility'])})</span></div>"
        f'<div class="card tile"><b>{num(idx["sharpe"])}</b><span>Sharpe ratio '
        f"(index {num(bench['sharpe'])})</span></div>"
        f'<div class="card tile"><b>{pct(idx["max_drawdown"])}</b><span>Maximum '
        f"drawdown (index {pct(bench['max_drawdown'])})</span></div></div>"
    )
    risk_rows = [
        [
            name,
            pct(s["annual_return"]),
            pct(s["annual_volatility"]),
            num(s["sharpe"]),
            pct(s["max_drawdown"]),
            num(s["beta"]),
            pct(s["var_95"], 2),
            pct(s["es_95"], 2),
        ]
        for name, s in stats.items()
    ]
    years = sorted(result["calendar_returns"])
    cal_rows = [
        [
            str(y) + (" (part)" if y in (years[0], years[-1]) else ""),
            pct(result["calendar_returns"][y]["index"]),
            pct(result["calendar_returns"][y]["index_after_costs"]),
            pct(result["calendar_returns"][y]["benchmark"]),
        ]
        for y in years
    ]
    resets = result["resets"]
    review_rows = [
        [
            r["effective_date"],
            r["reference_date"],
            r["eligible"],
            len(r["added"]),
            ", ".join(r["added"]) or "–",
            pct(resets.loc[r["effective_date"], "turnover_one_way"], 0)
            if r["effective_date"] in resets.index.strftime("%Y-%m-%d")
            else "–",
        ]
        for r in result["reviews"]
    ]
    last = result["reviews"][-1]
    holding_rows = [[k, pct(v, 2)] for k, v in last["weights"].items()]
    sel, wt, uni = m["selection"], m["weighting"], m["universe"]
    rules = f"""<ul>
<li><b>Universe:</b> Nifty 100 members on the reference date (rebuilt from dated
NSE changes), with a price that day and trades on at least
{uni["liquidity_min_share"]:.0%} of the previous {uni["liquidity_sessions"]} sessions.</li>
<li><b>Signal:</b> {escape(m["signal"]["label"])} ({escape(_signal(m["signal"]))}),
winsorised and standardised across eligible stocks.</li>
<li><b>Selection:</b> {escape(sel["_note"])}</li>
<li><b>Weighting:</b> {escape(wt["_note"])}</li>
<li><b>Reviews:</b> {escape(m["review"]["_note"])}</li>
<li><b>Calculation:</b> price return (dividends excluded), base 1,000 on
{levels.index[0].date()}. Between reviews the index holds fixed shares, so
weights drift. {escape(m["costs"]["_note"])}</li></ul>"""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(m["short_name"])} index</title><style>{STYLE}</style></head><body><main>
<h1>{escape(m["name"])}</h1>
<p class="sub">Rules-based index factsheet · {levels.index[0].date()} to
{levels.index[-1].date()} · {len(result["reviews"])} quarterly reviews</p>
{tiles}
<div class="card">{chart}</div>
<h2>Risk and return (daily data)</h2>
<div class="card">{table(["Series", "Return a year", "Volatility", "Sharpe", "Max drawdown", f"Beta to {result['benchmark_id']}", "1-day VaR 95%", "1-day ES 95%"], risk_rows)}</div>
<h2>Calendar-year returns</h2>
<div class="card">{table(["Year", "Index", "After costs", bench_name], cal_rows)}</div>
<h2>Methodology</h2><div class="card">{rules}</div>
<h2>Reviews</h2>
<p>Average one-way turnover {pct(result["average_turnover"], 0)} a review.</p>
<div class="card">{table(["Effective", "Reference date", "Eligible", "Added", "Names added", "Turnover"], review_rows)}</div>
<h2>Constituents from {escape(last["effective_date"])}</h2>
<div class="card">{table(["Stock", "Weight at review"], holding_rows)}</div>
<p class="sub">Downloads: <a href="levels.csv">daily levels</a> ·
<a href="reviews.json">reviews and weights</a> · <a href="summary.json">summary</a></p>
</main></body></html>"""


def _signal(spec):
    if spec["name"] == "momentum":
        return f"return over {spec['lookback_months']} months, skipping the latest {spec['skip_months']}"
    return f"lowest volatility of daily returns over {spec['window_months']} months"
