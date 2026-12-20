"""CSV, JSON and HTML outputs of the fundamentals download."""

import json
from html import escape
from pathlib import Path

from ..research.factor_report import STYLE, table
from .audit import KEY_ITEMS


def write(result, table_rows, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    table_rows.to_csv(output / "fundamentals.csv", index=False, encoding="utf-8-sig")
    (output / "summary.json").write_text(
        json.dumps(result, indent=2, allow_nan=False), encoding="utf-8"
    )
    (output / "unavailable.json").write_text(
        json.dumps(result["audit"]["unavailable"], indent=2), encoding="utf-8"
    )
    (output / "report.html").write_text(render(result), encoding="utf-8")
    return output / "report.html"


def render(result):
    a = result["audit"]
    cov = a["coverage"]
    labels = list(KEY_ITEMS)
    coverage_rows = [
        [row["year"], row["companies"], *(row[label] for label in labels)]
        for row in cov["by_year"]
    ]
    calendar_rows = [
        [
            c["instrument_id"],
            ", ".join(c["period_ends"]),
            ", ".join(map(str, c["gaps_months"])),
        ]
        for c in a["irregular_calendars"]
    ]
    share_rows = [
        [s["instrument_id"], s["from"], s["to"], f"{s['ratio']:.2f}"]
        for s in a["share_count_changes"]
    ]
    reasons = {u["instrument_id"]: u["error"] for u in a["unavailable"]}
    missing_rows = [
        [cid, reasons.get(cid, "No saved download")] for cid in a["missing_companies"]
    ]
    items = "".join(
        f"<li><b>{escape(label)}</b>: {escape(' or '.join(fields))}</li>"
        for label, fields in KEY_ITEMS.items()
    )
    s = result["source"]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Financial statements: {escape(result["universe"])}</title>
<style>{STYLE}</style></head><body><main>
<h1>Financial statements for the research universe</h1>
<p class="sub">{escape(s["provider"])}; downloaded {escape(s["first_retrieved"])} to
{escape(s["last_retrieved"])}. {cov["configured_companies"]} companies configured;
{result["companies_with_statements"]} have statements.</p>
<div class="card warn"><p><b>How to read these figures.</b> Yahoo serves about the four
most recent fiscal years and keeps one version of each: a year that was later restated
shows the restated figures, and share counts are restated for later splits and bonus
issues. It does not say when a figure was published, so research assumes figures are
public a fixed time after the fiscal year ends (see the fundamentals guide).</p></div>
<h2>Coverage by the year a fiscal year ends</h2>
<p>Companies with each item. Most Indian companies end their fiscal year on 31 March.</p>
{table(["Year", "Companies", *labels], coverage_rows)}
<ul>{items}</ul>
<h2>Fiscal calendars that changed</h2>
<p>Consecutive fiscal years should end 12 months apart. A change of year end gives a
longer or shorter period that Yahoo still labels as 12 months, or leaves a year out.
Research does not use profit or revenue from these periods.</p>
{table(["Company", "Fiscal years ending", "Months between"], calendar_rows) if calendar_rows else "<p>None.</p>"}
<h2>Large changes in shares outstanding</h2>
<p>Changes of more than 25% between fiscal years. Splits and bonus issues are
already restated by Yahoo, so these should be mergers, rights issues or buy-backs.</p>
{table(["Company", "From", "To", "Ratio"], share_rows) if share_rows else "<p>None.</p>"}
<h2>Companies without statements</h2>
{table(["Company", "Reason"], missing_rows) if missing_rows else "<p>None.</p>"}
<h2>Downloads</h2><p><a href="fundamentals.csv">Every item (CSV)</a> ·
<a href="summary.json">Audit summary</a></p>
</main></body></html>"""
