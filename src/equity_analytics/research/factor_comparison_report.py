"""HTML, CSV and JSON outputs of the factor comparison."""

import json
from html import escape
from pathlib import Path

from .charts import bar_chart
from .factor_report import STYLE, num, pct, table


def write(result, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    result["growth"].to_csv(output / "monthly_returns.csv", index_label="month_end")
    result["score_correlation"].to_csv(output / "score_correlation.csv")
    result["spread_correlation"].to_csv(output / "spread_correlation.csv")
    summary = {
        k: result[k]
        for k in (
            "window",
            "months",
            "benchmark",
            "index",
            "rows",
            "score_correlation_months",
            "statement_notes",
            "dividend_check",
            "risk_free_rate",
        )
    }
    summary["score_correlation"] = result["score_correlation"].round(4).to_dict()
    summary["spread_correlation"] = result["spread_correlation"].round(4).to_dict()
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )
    (output / "report.html").write_text(render(result), encoding="utf-8")
    return output / "report.html"


def _pairs(corr):
    labels = list(corr.columns)
    return [
        (labels[i], labels[j], float(corr.iloc[i, j]))
        for i in range(len(labels))
        for j in range(i + 1, len(labels))
    ]


def conclusion(result):
    rows = result["rows"]
    months = result["months"]
    significant = {
        k: r
        for k, r in rows.items()
        if r["ic"]["t_stat"] and abs(r["ic"]["t_stat"]) >= 2
    }
    strongest = max(rows, key=lambda k: abs(rows[k]["ic"]["t_stat"] or 0))
    if significant:
        names = ", ".join(
            f"{k.lower()} (IC {num(r['ic']['mean'], 3)}, t = {num(r['ic']['t_stat'])})"
            for k, r in significant.items()
        )
        parts = [f"Over these {months} months only {names} predicted returns."]
    else:
        parts = [
            (
                f"Over these {months} months no factor's information coefficient "
                "was distinguishable from zero; the strongest was "
                f"{strongest.lower()} (t = {num(rows[strongest]['ic']['t_stat'])})."
            )
        ]
    edge = {k: r["portfolio"]["active_return"] for k, r in rows.items()}
    best, worst = max(edge, key=edge.get), min(edge, key=edge.get)
    parts.append(
        f"After costs the best portfolio was {best.lower()}, "
        f"{pct(abs(edge[best]))} a year {'ahead of' if edge[best] >= 0 else 'behind'} "
        f"the equal-weighted stocks it could hold; the worst was {worst.lower()}, "
        f"{pct(abs(edge[worst]))} {'ahead' if edge[worst] >= 0 else 'behind'}."
    )
    if "Multi-factor" in rows:
        m = rows["Multi-factor"]
        parts.append(
            f"The multi-factor portfolio returned {pct(m['portfolio']['annual_return'])} "
            f"a year at {pct(m['portfolio']['annual_volatility'])} volatility, against "
            f"{pct(m['universe']['annual_return'])} at "
            f"{pct(m['universe']['annual_volatility'])} for its universe."
        )
    singles = [c for c in result["score_correlation"].columns if c != "Multi-factor"]
    corr = result["score_correlation"].loc[singles, singles]
    pairs = sorted(_pairs(corr), key=lambda p: p[2])
    lo, hi = pairs[0], pairs[-1]
    parts.append(
        f"The most similar factors were {hi[0].lower()} and {hi[1].lower()} "
        f"(rank correlation {num(hi[2])}); the most opposed were {lo[0].lower()} and "
        f"{lo[1].lower()} ({num(lo[2])})."
    )
    return " ".join(parts)


def _matrix(corr):
    labels = list(corr.columns)
    return table(
        ["", *labels],
        [[a, *(num(corr.loc[a, b]) for b in labels)] for a in labels],
    )


def render(result):
    rows = result["rows"]
    labels = list(rows)
    signal_rows = [
        [
            k if not r["starts_later"] else f"{k} ({r['months']} months)",
            num(r["ic"]["mean"], 3),
            num(r["ic"]["t_stat"]),
            pct(r["ic"]["hit"], 0),
            pct(r["spread"]["mean"], 2),
            num(r["spread"]["t_stat"]),
        ]
        for k, r in rows.items()
    ]

    def name(k):
        r = rows[k]
        return (
            f"{k} (from {r['own_window'][0][:7]}, {r['months']} months)"
            if r["starts_later"]
            else k
        )

    portfolio_rows = [
        [
            name(k),
            pct(r["portfolio"]["annual_return"]),
            pct(r["universe"]["annual_return"]),
            pct(r["portfolio"]["active_return"]),
            pct(r["portfolio"]["annual_volatility"]),
            num(r["portfolio"]["sharpe"]),
            pct(r["portfolio"]["max_drawdown"]),
            pct(r["turnover"], 0),
        ]
        for k, r in rows.items()
    ]
    ic_svg = bar_chart(
        labels,
        [float(rows[k]["ic"]["mean"]) for k in labels],
        lambda v: "0" if abs(v) < 1e-9 else f"{v:+.3f}",
        height=260,
        title="Mean information coefficient by factor",
    )
    edge_svg = bar_chart(
        labels,
        [float(rows[k]["portfolio"]["active_return"]) for k in labels],
        lambda v: "0" if abs(v) < 1e-9 else f"{v * 100:+.1f}%",
        height=260,
        title="Top fifth after costs minus its equal-weighted universe, a year",
    )
    windows = "".join(
        f"<li><b>{escape(k)}:</b> holding months {escape(r['own_window'][0][:7])} "
        f"to {escape(r['own_window'][1][:7])} in its own study.</li>"
        for k, r in rows.items()
    )
    notes = result.get("statement_notes") or {}
    checks = result.get("dividend_check") or {}
    demergers = [d for d in notes.get("demergers", []) if d["material"]]
    demerger_text = ", ".join(
        f"{escape(d['instrument_id'])} ({escape(d['ex_date'])})" for d in demergers
    )
    splits = notes.get("share_basis_splits", [])
    split_text = (
        "; ".join(
            f"{escape(s['instrument_id'])} {s['ratio']:g}-for-1 on "
            f"{escape(s['split_date'])} (latest share count "
            f"{escape(s['latest_share_count'])})"
            for s in splits
        )
        or "none"
    )
    outliers = ", ".join(
        f"{escape(o['instrument_id'])} {escape(o['period_end'][:4])} ({o['ratio']:.2f})"
        for o in checks.get("outliers", [])
    )
    data_checks = (
        f"""<ul>
<li><b>Publication lag:</b> a fiscal year is used from
{notes.get("publication_lag_months")} months after it ends, and for at most
{notes.get("maximum_age_months")} months after it ends.</li>
<li><b>Share basis:</b> per-share dividends from the price data times shares
from the statements, against cash dividends paid in the same fiscal year:
median ratio {num(checks.get("median_ratio"))} over {checks.get("compared")}
company-years, {pct(checks.get("within_25_percent"), 0)} within 25%. A ratio
near 1 means prices and share counts are on the same basis. Outside 0.5–2:
{outliers or "none"}.</li>
<li><b>Splits applied to share counts</b> (after the vendor's latest share
count): {split_text}.</li>
<li><b>Material demergers:</b> {demerger_text or "none"}; statement-based scores
left out for {notes.get("blacked_out_stock_months")} stock-months until a
fiscal year after the ex-date was public.</li></ul>"""
        if notes
        else "<p>No study here uses financial statements.</p>"
    )
    first, last = result["window"]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Factor comparison</title><style>{STYLE}</style></head><body><main>
<h1>Factors compared on the point-in-time Nifty 100</h1>
<p class="sub">{len(rows)} factors · holding months ending {escape(first)} to
{escape(last)} ({result["months"]} months) · total returns · costs as in each
study</p>
<div class="card"><b>Conclusion.</b> {escape(conclusion(result))}</div>

<h2>1. Did the signal predict returns?</h2>
<p>Information coefficient (IC): rank correlation of each month's scores with the
next month's returns. The spread is the average monthly return of the top fifth
minus the bottom fifth.</p>
<div class="card">{table(["Factor", "Mean IC", "t-stat", "Positive months", "Top − bottom a month", "t-stat"], signal_rows)}</div>
<div class="card">{ic_svg}</div>

<h2>2. What would the portfolio have earned?</h2>
<p>The top fifth by score, equal weights, rebalanced monthly, after costs,
against the equal-weighted portfolio of every stock the factor could score
that month. The {escape(result["benchmark"])} (a price index) returned
{pct(result["index"]["annual_return"])} a year.</p>
<div class="card">{table(["Factor", "Top fifth a year", "Its universe", "Difference", "Volatility", "Sharpe", "Max drawdown", "Turnover a month"], portfolio_rows)}</div>
<div class="card">{edge_svg}</div>

<h2>3. How related are the factors?</h2>
<p>Average rank correlation between factors' scores across stocks, over
{result["score_correlation_months"]} month-ends (factors that start later are left out). Factors with low or negative
correlations diversify each other in a composite.</p>
<div class="card">{_matrix(result["score_correlation"])}</div>
<p>Correlation of the factors' monthly top-minus-bottom-fifth returns.</p>
<div class="card">{_matrix(result["spread_correlation"])}</div>

<h2>4. Data checks</h2><div class="card">{data_checks}</div>

<h2>5. Method</h2><div class="card"><ul>
<li><b>Rules:</b> each factor's own rules file, fixed before its first run;
here every study uses total returns and the results are cut to the months all
factors cover.</li>
{windows}
<li><b>Universe:</b> Nifty 100 members on each date, rebuilt from NSE's dated
changes.</li>
<li><b>Risk-free rate:</b> {pct(result["risk_free_rate"])} for Sharpe ratios.</li>
</ul></div>
<h2>6. Limitations</h2><div class="card"><ul>
<li>{result["months"]} months is short: an IC of 0.03 needs years of data to
tell apart from zero, so most results here are not statistically reliable.</li>
<li>Financial statements are the vendor's restated figures with an assumed
publication lag; see the fundamentals guide.</li>
<li>Price momentum and low volatility were first studied on price returns over
a longer window; their figures here differ for that reason.</li>
</ul></div>
<p class="sub">Downloads: <a href="monthly_returns.csv">monthly returns</a> ·
<a href="score_correlation.csv">score correlations</a> ·
<a href="spread_correlation.csv">spread correlations</a> ·
<a href="summary.json">summary</a></p>
</main></body></html>"""
