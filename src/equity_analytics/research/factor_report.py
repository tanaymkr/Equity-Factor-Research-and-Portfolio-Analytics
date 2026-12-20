"""HTML, CSV and JSON outputs of a factor study."""

import json
from html import escape
from pathlib import Path

from .charts import bar_chart, line_chart

STYLE = """
:root{color-scheme:light;--surface:#ffffff;--page:#f6f7f9;--text:#191919;
--muted:#5f6670;--grid:#e3e6ea;--axis:#9aa1a9;--series-1:#257de0;
--series-2:#f47230;--series-3:#00b894;--warn-bg:#fff4e0;--warn-line:#c77800}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;
--surface:#1f2124;--page:#191919;--text:#efefef;--muted:#a3a9b0;--grid:#33373c;
--axis:#6b7178;--series-1:#338ced;--series-2:#e76624;--series-3:#00a888;
--warn-bg:#3a2e17;--warn-line:#e0a030}}
:root[data-theme="dark"]{color-scheme:dark;--surface:#1f2124;--page:#191919;
--text:#efefef;--muted:#a3a9b0;--grid:#33373c;--axis:#6b7178;--series-1:#338ced;
--series-2:#e76624;--series-3:#00a888;--warn-bg:#3a2e17;--warn-line:#e0a030}
body{font:16px/1.55 system-ui,sans-serif;background:var(--page);color:var(--text);
margin:0;padding:24px 16px}main{max-width:1000px;margin:0 auto}
h1{font-size:1.7rem;margin:0 0 4px}h2{font-size:1.2rem;margin:36px 0 8px}
p.sub{color:var(--muted);margin:0 0 20px}
.card{background:var(--surface);border-radius:10px;padding:16px 18px;margin:12px 0}
.warn{background:var(--warn-bg);border-left:4px solid var(--warn-line)}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.tile b{display:block;font-size:1.6rem;font-variant-numeric:tabular-nums}
.tile span{color:var(--muted);font-size:.9rem}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:.93rem}
th,td{padding:7px 10px;text-align:right;border-bottom:1px solid var(--grid);white-space:nowrap}
th:first-child,td:first-child{text-align:left}th{color:var(--muted);font-weight:600}
svg{width:100%;height:auto;display:block}
.grid{stroke:var(--grid);stroke-width:1}.axis{stroke:var(--axis);stroke-width:1}
.tick{fill:var(--muted);font-size:11px}.label{fill:var(--text);font-size:12px}
.hit{fill:transparent}.hit:hover{fill:var(--axis);fill-opacity:.4}
li{margin:6px 0}a{color:var(--series-1)}
"""


def pct(v, digits=1):
    return "–" if v is None else f"{v * 100:.{digits}f}%"


def num(v, digits=2):
    return "–" if v is None else f"{v:.{digits}f}"


def table(headers, rows):
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in row) + "</tr>"
        for row in rows
    )
    return f'<div class="scroll"><table><tr>{head}</tr>{body}</table></div>'


def _month(ts):
    return ts.strftime("%b %Y")


def write(result, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    series = result["series"]
    series.to_csv(output / "monthly_returns.csv", index_label="month_end")
    result["ic"].rename("ic").to_csv(output / "ic.csv", index_label="month_end")
    result["quintiles"].to_csv(output / "quintile_returns.csv", index_label="month_end")
    result["trades"].to_csv(output / "holdings.csv", index_label="month_end")
    summary = {
        k: result[k]
        for k in (
            "rules",
            "universe",
            "membership",
            "benchmark_id",
            "price_dates",
            "stocks",
            "ic_summary",
            "spread_summary",
            "performance",
            "stale_price_months",
            "missing_returns",
        )
    }
    if result.get("return_basis", "price") != "price":
        summary["return_basis"] = result["return_basis"]
        summary["signal_coverage"] = result["signal_coverage"]
    if result.get("statement_notes"):
        summary["statement_notes"] = result["statement_notes"]
    summary["decay"] = {str(k): v for k, v in result["decay"].items()}
    summary["robustness"] = {str(k): v for k, v in result["robustness"].items()}
    summary["cost_sensitivity"] = {
        str(k): v for k, v in result["cost_sensitivity"].items()
    }
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )
    html = render(result)
    (output / "report.html").write_text(html, encoding="utf-8")
    return output / "report.html"


def render(result):
    rules = result["rules"]
    perf = result["performance"]
    full = perf["Full period"]
    factor = result.get("label", "Momentum")
    noun = factor.lower()
    strategy = full[f"{factor} (after costs)"]
    universe = full["Equal-weight universe"]
    index_name = f"{result['benchmark_id']} index"
    ic_full = result["ic_summary"]["Full period"]
    labels = [_month(d) for d in result["series"].index]

    membership = result.get("membership")
    bias = result["universe"].get("survivorship_biased") and not membership
    significant = ic_full["t_stat"] is not None and abs(ic_full["t_stat"]) >= 2
    if not significant:
        ic_verdict = "Not distinguishable from zero."
        signal_text = (
            f"Over this period {noun} did not predict returns in this universe: "
            f"the information coefficient averaged {num(ic_full['mean'], 3)} "
            f"(t = {num(ic_full['t_stat'])})."
        )
    else:
        direction = "predicted" if ic_full["mean"] > 0 else "inversely predicted"
        ic_verdict = f"Statistically significant: the signal {direction} returns."
        signal_text = (
            f"Over this period {noun} {direction} next month's returns: the "
            f"information coefficient averaged {num(ic_full['mean'], 3)} "
            f"(t = {num(ic_full['t_stat'])})."
        )
    edge = strategy["annual_return"] - universe["annual_return"]
    if abs(edge) < 0.02:
        portfolio_text = (
            f" The {noun} portfolio returned {pct(strategy['annual_return'])} a "
            f"year after costs against {pct(universe['annual_return'])} for "
            "simply owning every member in equal weights, so any difference from "
            f"the {escape(index_name)} came from equal weighting"
            + (" and survivorship bias" if bias else "")
            + f", not from {noun}."
        )
    else:
        word = "ahead of" if edge > 0 else "behind"
        portfolio_text = (
            f" After costs the {noun} portfolio was {pct(abs(edge))} a year "
            f"{word} the equal-weighted universe."
        )
    conclusion = escape(signal_text) + portfolio_text

    tiles = (
        '<div class="tiles">'
        f'<div class="card tile"><b>{num(ic_full["mean"], 3)}</b><span>Average '
        f"information coefficient (t = {num(ic_full['t_stat'])}). "
        f"{escape(ic_verdict)}</span></div>"
        f'<div class="card tile"><b>{pct(strategy["annual_return"])}</b><span>'
        f"{escape(factor)} portfolio a year, after costs</span></div>"
        f'<div class="card tile"><b>{pct(universe["annual_return"])}</b><span>'
        "Equal-weighted universe a year: the fair comparison</span></div>"
        f'<div class="card tile"><b>{pct(full[index_name]["annual_return"])}</b>'
        f"<span>{escape(index_name)} a year (cap-weighted)</span></div></div>"
    )

    warning = (
        '<div class="card warn"><b>Survivorship bias.</b> The universe is the '
        f"Nifty 100 list effective {escape(str(result['universe'].get('effective_on')))}, "
        "applied to earlier years. Companies that left the index after falling are "
        "missing and every stock shown survived to make the list, which inflates "
        "returns for any portfolio drawn from it. This is the main reason the "
        "equal-weighted universe beats the index by so much. Historical index "
        "lists are needed before these returns can be taken at face value.</div>"
        if bias
        else ""
    )
    if membership:
        share = membership["priced_member_months"] / membership["member_months"]
        never = membership["members_never_priced"]
        lo_n, hi_n = membership["members_per_date"]
        warning = (
            '<div class="card"><b>Point-in-time universe.</b> Each month uses the '
            "Nifty 100 list that was in force on that date, rebuilt from "
            f"{membership['changes']} dated NSE changes since "
            f"{escape(membership['point_in_time_from'])} ({lo_n}–{hi_n} members). "
            "Companies that later left the index are included while they were "
            "members, and companies that joined later are excluded until they "
            f"joined. {pct(share, 1)} of member-months have prices"
            + (
                "; members with no prices from the vendor: " + escape(", ".join(never))
                if never
                else ""
            )
            + ".</div>"
        )

    growth = []
    start = result["trades"]["start"].iloc[0]
    growth_labels = [_month(start), *labels]
    for name, short, color in (
        (f"{factor} (after costs)", factor, "--series-1"),
        ("Equal-weight universe", "Equal weight", "--series-3"),
        (index_name, result["benchmark_id"], "--series-2"),
    ):
        monthly = result["series"][name]
        if monthly.isna().any():
            raise ValueError(f"{name} has missing monthly returns")
        wealth = (1 + monthly).cumprod() * 100
        growth.append((short, color, [100.0, *(float(v) for v in wealth)]))
    growth_svg = line_chart(
        growth,
        growth_labels,
        lambda v: f"{v:,.0f}",
        title="Growth of 100 rupees",
    )
    ic_svg = bar_chart(
        labels,
        [float(v) for v in result["ic"]],
        lambda v: "0" if abs(v) < 1e-9 else f"{v:+.2f}",
        title="Monthly information coefficient",
    )
    q = result["quintiles"].mean()
    quintile_svg = bar_chart(
        [
            f"{c} {'(lowest)' if c == 'Q1' else '(highest)' if c == q.index[-1] else ''}".strip()
            for c in q.index
        ],
        [float(v) for v in q],
        lambda v: f"{v * 100:.2f}%",
        height=240,
        title=f"Average next-month return by {noun} quintile",
    )

    ic_rows = [
        [label, s["months"], num(s["mean"], 3), num(s["t_stat"]), pct(s["hit"], 0)]
        for label, s in result["ic_summary"].items()
    ]
    spread_rows = [
        [label, s["months"], pct(s["mean"], 2), num(s["t_stat"]), pct(s["hit"], 0)]
        for label, s in result["spread_summary"].items()
    ]
    decay_rows = [
        [f"{h} month{'s' if h > 1 else ''} ahead", num(s["mean"], 3), num(s["t_stat"])]
        for h, s in result["decay"].items()
    ]
    headline_months = result.get(
        "headline_robustness",
        rules["signal"].get("lookback_months", rules["signal"].get("window_months")),
    )
    statements = result.get("statement_notes")
    total = result.get("return_basis") == "total"
    robustness_label = rules["analysis"].get("robustness_label", "Lookback")
    robust_rows = [
        [
            (
                f"{lb}-{rules['signal']['skip_months']}"
                if rules["signal"]["name"] == "momentum"
                else f"{lb} months"
            )
            + (" (headline)" if lb == headline_months else ""),
            num(s["mean"], 3),
            num(s["t_stat"]),
            pct(s["hit"], 0),
        ]
        for lb, s in result["robustness"].items()
    ]
    perf_sections = ""
    for label, block in perf.items():
        rows = []
        for name, s in block.items():
            rows.append(
                [
                    name,
                    pct(s["annual_return"]),
                    pct(s["annual_volatility"]),
                    num(s["sharpe"]),
                    pct(s["max_drawdown"]),
                    pct(s.get("active_return")) if "active_return" in s else "–",
                    num(s.get("information_ratio")) if "active_return" in s else "–",
                ]
            )
        months = next(iter(block.values()))["months"]
        perf_sections += f"<h3>{escape(label)} ({months} months)</h3>" + table(
            [
                "Series",
                "Return a year",
                "Volatility",
                "Sharpe",
                "Max drawdown",
                f"vs {index_name} a year",
                "Information ratio",
            ],
            rows,
        )
    cost_rows = [
        [
            f"{bps} bps per side",
            pct(s["annual_return"]),
            num(s["sharpe"]),
            pct(s["active_return"]),
        ]
        for bps, s in result["cost_sensitivity"].items()
    ]
    turnover = result["trades"]["turnover_one_way"].iloc[1:].mean()
    holdings = result["trades"]["holdings"]

    s, p, c = rules["signal"], rules["portfolio"], rules["costs"]
    entry_text = (
        "A stock enters once its first fiscal year is public, "
        f"{headline_months} months after the year ends."
        if statements
        else f"A stock enters once it has\n{headline_months} months of history."
    )
    returns_text = (
        "total returns for stocks (dividends reinvested); the index is a price "
        "index, so it trails a total-return comparison by roughly its dividend "
        "yield (about 1–1.5% a year)."
        if total
        else "price returns for stocks and the index (dividends excluded\nfrom "
        "both)."
    )
    dividend_limitation = (
        "<li>Returns include dividends but the index does not; the "
        "equal-weighted universe, on the same basis as the portfolio, is the fair "
        "comparison.</li>"
        if total
        else "<li>Dividends are excluded; equal-weighted portfolios of large caps "
        "have similar\ndividend yields to the index, so comparisons are broadly "
        "unaffected.</li>"
    )
    statement_limitations = ""
    if statements:
        material = [d for d in statements["demergers"] if d["material"]]
        names = ", ".join(sorted({d["instrument_id"] for d in material}))
        statement_limitations = (
            "<li>Financial statements from Yahoo Finance: about four fiscal years, "
            "one restated version of each and no publication dates, so a fiscal "
            f"year is assumed public {headline_months} months after it ends. "
            "Restated years can describe a company as it was later redrawn "
            "(restatement bias).</li>"
            f"<li>{pct(result['signal_coverage'], 0)} of member-months have a "
            "score; companies the vendor has no statements for are left out.</li>"
            + (
                f"<li>Around material demergers ({escape(names)}), scores built on "
                "statements are left out from the ex-date until the first fiscal "
                "year after it is public "
                f"({statements['blacked_out_stock_months']} stock-months).</li>"
                if material
                else ""
            )
        )
    method = f"""<ul>
<li><b>Universe:</b> {result["stocks"]} Nifty 100 stocks with daily prices
{result["price_dates"][0]} to {result["price_dates"][1]}, after the
corporate-action corrections. {entry_text}</li>
<li><b>Signal:</b> {escape(signal_text_for(s))}, winsorised at the
{s["winsorise"][0]:.0%}/{s["winsorise"][1]:.0%} percentiles and standardised each
month.</li>
<li><b>Analysis:</b> Spearman rank correlation between the signal and the next
month's return (information coefficient), and the average next-month return of
each fifth of stocks ranked by the signal.</li>
<li><b>Portfolio:</b> the top {p["top_fraction"]:.0%} of stocks by signal
({holdings.min()}–{holdings.max()} names), equal weights, rebalanced on the
{escape(p["rebalance"])}.</li>
<li><b>Costs:</b> {c["bps_per_side"]} basis points per side on every rupee traded.
{escape(c["_basis"])}</li>
<li><b>Returns:</b> {returns_text} Sharpe ratios use a {rules["risk_free_rate"]:.1%} risk-free rate.</li>
<li><b>Test period:</b> holding months ending on or after
{escape(rules["test_period_from"])} were held back and are reported separately.
Rules were fixed before the first run.</li></ul>"""

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(factor)} study</title><style>{STYLE}</style></head><body><main>
<h1>{escape(factor)} in Indian large caps</h1>
<p class="sub">{escape(factor)} on the Nifty 100 · {labels[0]} to {labels[-1]} ·
{len(labels)} holding months</p>
{warning}
{tiles}
<div class="card"><b>Conclusion.</b> {conclusion}</div>

<h2>Growth of ₹100</h2><div class="card">{growth_svg}</div>

<h2>1. Signal analysis</h2>
<p>Information coefficient (IC): rank correlation of this month's signal with
next month's returns. Values of 0.03–0.05 are useful in practice; the t-statistic
tests whether the average differs from zero.</p>
<div class="card">{table(["Period", "Months", "Mean IC", "t-stat", "Positive months"], ic_rows)}</div>
<div class="card">{ic_svg}</div>
<h3>Quintile returns</h3>
<div class="card">{quintile_svg}</div>
<div class="card">{table(["Top minus bottom fifth", "Months", "Mean a month", "t-stat", "Positive months"], spread_rows)}</div>
<h3>Decay and robustness</h3>
<p>Mean IC against the single month that starts h−1 months after the signal
date, and IC for other {escape(robustness_label.lower())}s (reported to show whether the conclusion
depends on the headline choice; not used to pick the signal).</p>
<div class="card">{table(["Horizon", "Mean IC", "t-stat"], decay_rows)}</div>
<div class="card">{table([robustness_label, "Mean IC", "t-stat", "Positive months"], robust_rows)}</div>

<h2>2. Backtest</h2>
<p>Average one-way turnover {pct(turnover, 0)} a month
(about {turnover * 12:.1f}× a year).</p>
<div class="card">{perf_sections}</div>
<h3>Cost sensitivity (full period)</h3>
<div class="card">{table(["Cost", "Return a year", "Sharpe", f"vs {index_name} a year"], cost_rows)}</div>

<h2>3. Method</h2><div class="card">{method}</div>
<h2>4. Limitations</h2><div class="card"><ul>
<li>Survivorship bias, described above.</li>
<li>About {len(labels) // 12} years of monthly data: one market regime, and too
few observations to detect a small IC reliably.</li>
<li>Vendor prices (Yahoo Finance) with documented corrections; other errors may
remain.</li>
{dividend_limitation}{statement_limitations}
<li>Costs are estimates; market impact rises with portfolio size.</li></ul></div>
<p class="sub">Downloads: <a href="monthly_returns.csv">monthly returns</a> ·
<a href="ic.csv">IC</a> · <a href="quintile_returns.csv">quintile returns</a> ·
<a href="holdings.csv">holdings</a> · <a href="summary.json">summary</a></p>
</main></body></html>"""


SIGNAL_TEXT = {
    "earnings_yield": "profit from continuing operations over market value",
    "book_to_price": "shareholders' equity over market value",
    "return_on_equity": "profit over shareholders' equity",
    "low_leverage": "minus debt over equity, for companies outside Financial "
    "Services",
    "size": "minus the logarithm of market value, so smaller companies "
    "score higher",
    "revenue_growth": "revenue growth over the previous fiscal year",
    "profit_growth": "profit growth over the previous fiscal year, when that "
    "year's profit was positive",
}


def _component_text(spec):
    name = spec["name"]
    if name in SIGNAL_TEXT:
        return f"{name.replace('_', ' ')} ({SIGNAL_TEXT[name]})"
    return spec.get("label", name.replace("_", " ")).lower()


def signal_text_for(spec):
    if "components" in spec:
        from .factor_study import component_specs

        parts = [_component_text(c) for c in component_specs(spec)]
        joined = ", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]
        need = spec.get("minimum_components", len(parts))
        return f"the average of the standardised {joined}" + (
            f"; a stock needs at least {need} of the {len(parts)}"
            if need < len(parts)
            else ""
        )
    if spec["name"] in SIGNAL_TEXT:
        return SIGNAL_TEXT[spec["name"]]
    if spec["name"] == "dividend_yield":
        return (
            f"dividends paid over the last {spec['window_months']} months, each as "
            "a fraction of the share price the day before it went ex-dividend"
        )
    if spec["name"] == "momentum":
        return (
            f"return from month-end t-{spec['lookback_months']} to "
            f"t-{spec['skip_months']} (the latest month is skipped because "
            "one-month returns tend to reverse)"
        )
    return (
        f"minus the annualised volatility of daily returns over the last "
        f"{spec['window_months']} months (about {spec['window_months'] * 21} "
        "sessions), so calmer stocks score higher"
    )
